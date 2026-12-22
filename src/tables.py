"""Build the study tables from the clean files."""
import zipfile

import numpy as np
import pandas as pd

from .acs import REPLICATES
from .config import (BASE_YEAR, CLEAN, COUNTIES, HOURS_PER_MONTH, INDUSTRIES, INPUTS,
                     MAX_MOE, MIN_WORKERS, NAMES, NO_COUNTY, POOL, POOL_NAME, RAW,
                     RESTRICTED, STATE, TABLES, YEAR)

ORDER = list(NAMES.values()) + [POOL_NAME]
GROUPS = ["Not Hispanic", "Hispanic"]


def weighted_mean(x: pd.Series, d: pd.DataFrame) -> tuple:
    """Weighted mean and 90% margin of error, successive difference replication."""
    w = d[["PWGTP"] + REPLICATES].to_numpy(float)
    est = x.to_numpy(float) @ w / w.sum(axis=0)
    return est[0], 1.645 * np.sqrt(4 / 80 * ((est[1:] - est[0]) ** 2).sum())


def tidy(d: pd.DataFrame) -> pd.DataFrame:
    """Order counties as in config and add industry names."""
    d = d.assign(county=pd.Categorical(d["county"], ORDER, ordered=True))
    if "industry" in d:
        d.insert(d.columns.get_loc("industry") + 1, "industry_name",
                 d["industry"].map(INDUSTRIES))
    keys = [c for c in ("industry", "county", "ethnicity", "sample") if c in d]
    return d.sort_values(keys).reset_index(drop=True)


def prices() -> pd.Series:
    """BEA regional price parity (US = 100) of each county's metro area, YEAR."""
    with zipfile.ZipFile(RAW / "rpp.zip") as z:
        name = next(n for n in z.namelist() if n.startswith("MARPP_MSA"))
        d = pd.read_csv(z.open(name), dtype=str, encoding="latin-1")
    d.columns = d.columns.str.strip()
    d["cbsa"] = d["GeoFIPS"].str.extract(r"(\d{5})")
    d = d[d["Description"].str.strip().eq("RPPs: All items")].set_index("cbsa")
    return pd.Series({n: float(d.loc[c, str(YEAR)]) for n, c in COUNTIES.values()})


def earnings_table(q: pd.DataFrame) -> pd.DataFrame:
    """Employment, growth, nominal and price-adjusted earnings by ethnicity."""
    q = q.set_index(["county", "industry", "ethnicity", "year"])
    rpp, rows = prices(), []
    for c in NAMES.values():
        for i in INDUSTRIES:
            total = q.loc[(c, "00", "All", YEAR), "employment"]
            for e in GROUPS:
                now, then = q.loc[(c, i, e, YEAR)], q.loc[(c, i, e, BASE_YEAR)]
                rows.append({
                    "county": c, "industry": i, "ethnicity": e,
                    "industry_share_of_jobs_pct":
                        100 * q.loc[(c, i, "All", YEAR), "employment"] / total,
                    f"employment_{YEAR}": now["employment"],
                    f"employment_change_{BASE_YEAR}_{YEAR}":
                        now["employment"] - then["employment"],
                    f"employment_change_pct_{BASE_YEAR}_{YEAR}":
                        100 * (now["employment"] / then["employment"] - 1),
                    "monthly_earnings": now["monthly_earnings"],
                    "price_parity": rpp[c],
                    "monthly_earnings_price_adjusted":
                        now["monthly_earnings"] / rpp[c] * 100,
                })
    return tidy(pd.DataFrame(rows))


def subsector_table(q: pd.DataFrame) -> pd.DataFrame:
    q = q[(q["year"] == YEAR) & q["ethnicity"].isin(GROUPS)].copy()
    two = q["industry"].astype(str).str[:2]
    q["subsector"] = q["industry"]
    q["industry"] = two.replace({"31": "31-33", "32": "31-33", "33": "31-33"})
    q = q[q["industry"].isin(INDUSTRIES)]
    return tidy(q[["county", "industry", "subsector", "ethnicity", "employment",
                   "monthly_earnings"]])


def gap_decomposition(q: pd.DataFrame) -> pd.DataFrame:
    """Split each county's earnings gap (non-Hispanic minus Hispanic, all sectors).

    Industry mix: different shares of jobs, valued at the two groups' mean pay.
    Pay within industry: different pay, weighted by the two groups' mean share.
    The two parts add up to the gap exactly. This is accounting, not causal.
    """
    q = q[(q["year"] == YEAR) & (q["industry"] != "00")]
    rows = []
    for c, d in q.groupby("county"):
        pay = d.pivot(index="industry", columns="ethnicity", values="monthly_earnings")
        jobs = d.pivot(index="industry", columns="ethnicity", values="stable_employment")
        ok = pay[GROUPS].notna().all(axis=1) & jobs[GROUPS].notna().all(axis=1)
        pay = pay.loc[ok, GROUPS]
        share = jobs.loc[ok, GROUPS] / jobs.loc[ok, GROUPS].sum()
        n, h = GROUPS
        mix = ((share[n] - share[h]) * pay.mean(axis=1)).sum()
        within = ((pay[n] - pay[h]) * share.mean(axis=1)).sum()
        rows.append({"county": c, "earnings_not_hispanic": (share[n] * pay[n]).sum(),
                     "earnings_hispanic": (share[h] * pay[h]).sum(), "gap": mix + within,
                     "industry_mix": mix, "pay_within_industry": within,
                     "industry_mix_pct_of_gap": 100 * mix / (mix + within),
                     "sectors_used": int(ok.sum())})
    return tidy(pd.DataFrame(rows))


def qcew_private_jobs(area: str) -> pd.Series:
    """Private QCEW jobs in one area by industry code; NaN where withheld."""
    d = pd.read_csv(RAW / f"qcew_{area}.csv", dtype=str)
    d = d[d["own_code"] == "5"].set_index("industry_code")
    return d["annual_avg_emplvl"].astype(float).where(d["disclosure_code"] != "N")


def qcew_check(q: pd.DataFrame) -> pd.DataFrame:
    """Compare private QWI jobs with private QCEW jobs.

    Government jobs are left out because QCEW withholds many of those cells.
    QCEW keeps jobs without a county in a separate area, while QWI assigns every
    job to a county, so QWI county counts run higher. The last column is the share
    of Texas jobs in the industry that QCEW leaves without a county.
    """
    q = q[(q["year"] == YEAR) & (q["ethnicity"] == "All")].set_index(["county", "industry"])
    no_county = 100 * qcew_private_jobs(NO_COUNTY) / qcew_private_jobs(STATE)
    rows = []
    for fips, c in NAMES.items():
        jobs = qcew_private_jobs(fips)
        for i in INDUSTRIES:
            rows.append({"county": c, "industry": i,
                         "qwi_private_jobs": q.loc[(c, i), "employment"],
                         "qcew_private_jobs": jobs[i],
                         "texas_jobs_without_county_pct": no_county[i]})
    d = pd.DataFrame(rows)
    d.insert(4, "qwi_over_qcew", d["qwi_private_jobs"] / d["qcew_private_jobs"])
    return tidy(d)


def cells(d: pd.DataFrame):
    """Yield every ACS cell, for all workers and for full-time, year-round ones."""
    pooled = d[d["county"].isin(POOL)].assign(county=POOL_NAME)
    d = pd.concat([d, pooled], ignore_index=True)
    for sample, s in (("all workers", d), ("full-time, year-round", d[d["full_time"]])):
        for (c, i, e), g in s.groupby(["county", "industry", "ethnicity"]):
            yield {"county": c, "industry": i, "ethnicity": e, "sample": sample,
                   "workers_in_sample": len(g)}, g


def acs_profile(d: pd.DataFrame) -> pd.DataFrame:
    """Median hourly wage and household size, by county, industry and ethnicity."""
    rows = []
    for key, g in cells(d):
        s = g.sort_values("hourly_wage")
        cum = s["PWGTP"].cumsum()
        home = g[g["household_size"].notna()]
        size, moe = weighted_mean(home["household_size"], home)
        rows.append({**key, "median_hourly_wage":
                     s.loc[cum >= cum.iloc[-1] / 2, "hourly_wage"].iloc[0],
                     "household_size": size, "household_size_moe90": moe,
                     "small_sample": len(g) < MIN_WORKERS})
    return tidy(pd.DataFrame(rows))


def family_types(d: pd.DataFrame) -> pd.DataFrame:
    """Share of workers in each MIT family type, by county and ethnicity."""
    s = d.groupby(["county", "ethnicity", "family_type"])["PWGTP"].sum()
    s = (100 * s / s.groupby(["county", "ethnicity"]).transform("sum")).unstack(fill_value=0)
    return tidy(s.reset_index().rename_axis(columns=None))


def living_wages() -> pd.DataFrame:
    """Living wages supplied by the user; falls back to the El Paso template."""
    path = INPUTS / "living_wage.csv"
    if not path.exists():
        path = INPUTS / "living_wage_template.csv"
        print("  inputs/living_wage.csv not found: using the El Paso template only")
    w = pd.read_csv(path)
    w["family_type"] = [f"{a}A{k}W{c}C" for a, k, c in
                        zip(w["adults"], w["working_adults"], w["children"])]
    assert not w.duplicated(["county", "family_type"]).any()
    assert w["county"].isin(NAMES.values()).all()
    return w[["county", "family_type", "hourly_wage"]].rename(
        columns={"hourly_wage": "living_wage_hourly"})


def adequacy_table(earn: pd.DataFrame, w: pd.DataFrame) -> pd.DataFrame:
    """Average QWI earnings as a percentage of the monthly living wage."""
    d = earn[["county", "industry", "ethnicity", "monthly_earnings"]].merge(w, on="county")
    d["living_wage_monthly"] = d["living_wage_hourly"] * HOURS_PER_MONTH
    d["earnings_pct_of_living_wage"] = 100 * d["monthly_earnings"] / d["living_wage_monthly"]
    return tidy(d)


def below_table(d: pd.DataFrame, w: pd.DataFrame) -> pd.DataFrame:
    """Share of workers paid below each living wage (ACS).

    Pooled border counties compare each worker with their own county's threshold.
    """
    rows = []
    for ftype, t in w.groupby("family_type"):
        level = t.set_index("county")["living_wage_hourly"]
        x = d[d["county"].isin(level.index)].copy()
        x["below"] = x["hourly_wage"] < x["county"].map(level)
        for key, g in cells(x):
            if key["county"] == POOL_NAME and not set(POOL) <= set(level.index):
                continue
            share, moe = weighted_mean(100 * g["below"], g)
            rows.append({**key, "family_type": ftype, "share_below_pct": share,
                         "moe90": moe,
                         "use_with_caution": len(g) < MIN_WORKERS or moe > MAX_MOE})
    return tidy(pd.DataFrame(rows))


def main() -> None:
    q = pd.read_csv(CLEAN / "qwi_sector.csv", dtype={"industry": str})
    private = pd.read_csv(CLEAN / "qwi_sector_private.csv", dtype={"industry": str})
    sub = pd.read_csv(CLEAN / "qwi_subsector.csv", dtype={"industry": str})
    acs = pd.read_pickle(CLEAN / "acs_workers.pkl")
    w = living_wages()
    earn = earnings_table(q)
    public = {
        "1_earnings_by_ethnicity": earn,
        "2_subsectors": subsector_table(sub),
        "3_gap_decomposition": gap_decomposition(q),
        "4_acs_wages_households": acs_profile(acs),
        "5_family_types": family_types(acs),
        "6_qwi_vs_qcew": qcew_check(private),
    }
    restricted = {
        "7_earnings_vs_living_wage": adequacy_table(earn, w),
        "8_share_below_living_wage": below_table(acs, w),
    }
    for folder, tables in ((TABLES, public), (RESTRICTED, restricted)):
        folder.mkdir(parents=True, exist_ok=True)
        for name, t in tables.items():
            t.round(3).to_csv(folder / f"{name}.csv", index=False)
            print(f"  {folder.name}/{name}.csv: {len(t)} rows")
    with pd.ExcelWriter(RESTRICTED / "all_tables.xlsx") as x:
        for name, t in {**public, **restricted}.items():
            t.round(3).to_excel(x, sheet_name=name[:31], index=False, freeze_panes=(1, 0))
