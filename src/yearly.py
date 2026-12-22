"""Hispanic pay gap year by year, from QWI and from the ACS 1-year microdata."""
import zipfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from . import gap
from .acs import REPLICATES, industry, puma_to_county
from .config import (ACS_YEARS, CLEAN, CPI, HOURLY_RANGE, MAX_MOE, MIN_WORKERS, NAMES,
                     POOL, RAW, TABLES)

# From 2019 the ACS reports exact weeks worked; before, only these ranges. All years
# use the mean of each range (2019 and 2021, all Texas).
WEEK_RANGES = [0, 13, 26, 39, 47, 49, 52]
WEEKS = [6.4, 21.1, 32.6, 42.3, 48.2, 52.0]
STEPS = {"0. none": 0, "3. + education": 3}
ALL, OTHER = "All 14 counties", "Other 9 counties"
BORDER_POOL = "Hidalgo, Webb and Cameron"
PERIODS = {"start": [2012, 2013, 2014], "end": [2022, 2023, 2024]}


def weeks_worked(d: pd.DataFrame) -> pd.Series:
    """Weeks worked on one scale for all years, from WKWN or the older WKW."""
    if "WKWN" in d:
        return pd.cut(d["WKWN"], WEEK_RANGES, labels=WEEKS).astype(float)
    # WKW runs from 1 (50 to 52 weeks) to 6 (13 weeks or less)
    return d["WKW"].map(dict(zip(range(6, 0, -1), WEEKS)))


def clean(year: int) -> pd.DataFrame:
    """Employees aged 18 to 64 in the study counties, one ACS year."""
    county = puma_to_county("tract_to_puma.txt" if year >= 2022 else "tract_to_puma_2010.txt")
    cols = ["PUMA", "PWGTP", "ADJINC", "AGEP", "COW", "WAGP", "WKHP", "WKW", "WKWN", "HISP",
            "NAICSP", "SEX", "SCHL", "NATIVITY", "CIT", "ENG", "SOCP"] + REPLICATES
    text = {c: str for c in ("PUMA", "puma", "NAICSP", "naicsp", "SOCP", "socp")}
    with zipfile.ZipFile(RAW / f"acs_persons_{year}.zip") as z:
        name = next(n for n in z.namelist() if n.endswith(".csv"))
        # The 2014 file marks empty wages and hours with a space
        d = pd.read_csv(z.open(name), usecols=lambda c: c.upper() in cols, dtype=text,
                        na_values=[" "])
    d.columns = d.columns.str.upper()
    d["county"] = d["PUMA"].str.zfill(5).map(county)
    d["industry"] = industry(d["NAICSP"])
    d["weeks"] = weeks_worked(d)
    d = d[d["county"].notna() & d["AGEP"].between(18, 64) & d["COW"].between(1, 5)
          & (d["WAGP"] > 0) & (d["WKHP"] > 0) & (d["weeks"] > 0) & (d["industry"] != "")].copy()
    real = d["ADJINC"] / 1e6 * CPI[2025] / CPI[year]
    d["hourly_wage"] = d["WAGP"] * real / (d["WKHP"] * d["weeks"])
    d = d[d["hourly_wage"].between(*HOURLY_RANGE)]
    d["ethnicity"] = np.where(d["HISP"] > 1, "Hispanic", "Not Hispanic")
    d["full_time"] = (d["WKHP"] >= 35) & (d["weeks"] >= 50)
    return d.reset_index(drop=True)


def average_pay(g: pd.DataFrame) -> dict:
    """Gap in average pay and Hispanic share, measured as close to QWI as the ACS allows.

    Private, state and local employees who worked 50 weeks or more.
    """
    g = g[(g["COW"] != 5) & (g["weeks"] >= 50)]
    h = (g["ethnicity"] == "Hispanic").to_numpy()
    w = g[["PWGTP"] + REPLICATES].to_numpy(float)
    pay = w * g["WAGP"].to_numpy(float)[:, None]
    ratio = (pay[h].sum(0) / w[h].sum(0)) / (pay[~h].sum(0) / w[~h].sum(0))
    se = np.sqrt(4 / 80 * ((ratio[1:] - ratio[0]) ** 2).sum())
    return {"acs_gap_pct": 100 * (ratio[0] - 1), "acs_moe90": 164.5 * se,
            "acs_hispanic_share": 100 * w[h, 0].sum() / w[:, 0].sum()}


def acs_year(year: int) -> tuple:
    """Hourly gap in each area for one year, and average pay by county for the QWI check."""
    d = clean(year)
    named = ["El Paso", "Dallas"] + POOL
    samples = {ALL: d, "El Paso": d[d["county"] == "El Paso"], "Dallas": d[d["county"] == "Dallas"],
               BORDER_POOL: d[d["county"].isin(POOL)], OTHER: d[~d["county"].isin(named)]}
    rows = []
    for area, g in samples.items():
        x, ends = gap.design(g)
        # Areas with several counties compare workers inside the same county.
        within = gap.dummies(g["county"]).to_numpy(float)
        smaller = int(g["ethnicity"].value_counts().min())
        for step, i in STEPS.items():
            pct, moe = gap.estimate(g, np.hstack([x[:, :ends[i]], within]))
            rows.append({"area": area, "year": year, "controls": step, "gap_pct": pct,
                         "moe90": moe, "workers_in_sample": len(g),
                         "workers_in_smaller_group": smaller,
                         "use_with_caution": smaller < MIN_WORKERS or moe > MAX_MOE})
    check = [{"county": c, "year": year, **average_pay(d[d["county"] == c])}
             for c in ("El Paso", "Dallas")]
    return rows, check


def change(t: pd.DataFrame) -> pd.DataFrame:
    """Change in the gap between the first and last three years, in points.

    ACS years are independent samples, so their margins combine as a root sum of squares.
    """
    rows = []
    for (area, step), g in t.groupby(["area", "controls"], sort=False):
        g = g.set_index("year")
        first, last = (g.loc[years] for years in PERIODS.values())
        rows.append({"area": area, "controls": step, "gap_2012_2014": first["gap_pct"].mean(),
                     "gap_2022_2024": last["gap_pct"].mean(),
                     "change": last["gap_pct"].mean() - first["gap_pct"].mean(),
                     "moe90": np.sqrt((first["moe90"] ** 2).sum() + (last["moe90"] ** 2).sum()) / 3})
    return pd.DataFrame(rows)


def qwi_gap(d: pd.DataFrame) -> pd.DataFrame:
    """Gap in average monthly earnings, all industries, by county and year."""
    w = d.pivot(index=["county", "year"], columns="ethnicity", values="monthly_earnings")
    w = w.loc[list(NAMES.values())].reset_index()
    return pd.DataFrame({"county": w["county"], "year": w["year"],
                         "earnings_hispanic": w["Hispanic"],
                         "earnings_not_hispanic": w["Not Hispanic"],
                         "gap_pct": 100 * (w["Hispanic"] / w["Not Hispanic"] - 1)})


def source_check(acs: pd.DataFrame, qwi: pd.DataFrame) -> pd.DataFrame:
    """The same gap, and the Hispanic share of workers, in the ACS and in QWI."""
    jobs = qwi.pivot(index=["county", "year"], columns="ethnicity", values="employment")
    share = (100 * jobs["Hispanic"] / jobs["All"]).rename("qwi_hispanic_share").reset_index()
    gaps = qwi_gap(qwi)[["county", "year", "gap_pct"]].rename(columns={"gap_pct": "qwi_gap_pct"})
    t = gaps.merge(share).merge(acs, how="left")
    return t[t["county"].isin(acs["county"]) & (t["year"] >= min(ACS_YEARS))]


def build() -> dict:
    """The yearly tables. The ACS part takes about half a minute on four cores."""
    qwi = pd.read_csv(CLEAN / "qwi_yearly.csv")
    with ProcessPoolExecutor(4) as pool:
        years = list(pool.map(acs_year, ACS_YEARS))
    rows, check = ([r for y in years for r in y[i]] for i in (0, 1))
    order = {a: i for i, a in enumerate(["El Paso", BORDER_POOL, "Dallas", OTHER, ALL])}
    t = pd.DataFrame(rows).sort_values(["area", "controls", "year"], ignore_index=True,
                                       key=lambda c: c.map(order) if c.name == "area" else c)
    return {"13_yearly_earnings_gap": qwi_gap(qwi),
            "14_yearly_wage_gap": t, "15_change_in_wage_gap": change(t),
            "16_yearly_source_check": source_check(pd.DataFrame(check), qwi)}


def main() -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    for name, t in build().items():
        t.round(3).to_csv(TABLES / f"{name}.csv", index=False)
        print(f"  {name}: {len(t)} rows")
