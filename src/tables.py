"""Build the study tables from the clean files."""
import zipfile

import numpy as np
import pandas as pd

from . import gap, living_wage, pay, thresholds
from .acs import REPLICATES
from .config import (BASE_YEAR, CLEAN, COUNTIES, FAMILIES, INDUSTRIES,
                     LIVING_WAGE, MAX_MOE, MIN_WORKERS, MULTIPLES, NAMES, NO_COUNTY, POOL, POOL_NAME, RAW,
                     SECTOR, STATE, TABLES, YEAR)

ORDER = list(NAMES.values()) + [POOL_NAME]
GROUPS = ["Not Hispanic", "Hispanic"]


def weighted_mean(x: pd.Series, d: pd.DataFrame) -> tuple:
    """Weighted mean and 90% margin of error, successive difference replication."""
    if d.empty:
        return np.nan, np.nan
    w = d[["PWGTP"] + REPLICATES].to_numpy(float)
    # A replicate weight can sum to zero in a tiny cell; its margin is then missing.
    with np.errstate(invalid="ignore"):
        est = x.to_numpy(float) @ w / w.sum(axis=0)
    return est[0], 1.645 * np.sqrt(4 / 80 * ((est[1:] - est[0]) ** 2).sum())


def tidy(d: pd.DataFrame) -> pd.DataFrame:
    """Order counties as in config and add industry names."""
    d = d.assign(county=pd.Categorical(d["county"], ORDER, ordered=True))
    if "industry" in d:
        d.insert(d.columns.get_loc("industry") + 1, "industry_name",
                 d["industry"].map(INDUSTRIES))
    keys = [c for c in ("industry", "county", "ethnicity", "sample", "family", "benchmark")
            if c in d]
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
    q["industry"] = two.replace(SECTOR)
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
            if (c, i) not in q.index:  # no private public administration
                continue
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


def household_types(d: pd.DataFrame) -> pd.DataFrame:
    """Share of workers in each household type, by county and ethnicity."""
    d = d[d["household_type"].notna()]
    s = d.groupby(["county", "ethnicity", "household_type"])["PWGTP"].sum()
    s = (100 * s / s.groupby(["county", "ethnicity"]).transform("sum")).unstack(fill_value=0)
    return tidy(s.reset_index().rename_axis(columns=None))


def benchmark_table(budget: pd.DataFrame) -> pd.DataFrame:
    """Pay each worker needs under every benchmark, by county and family.

    The poverty lines use the renter threshold. The living wage is before tax.
    """
    line = thresholds.base()["renter"]
    pay = budget.set_index(["county", "adults", "working_adults", "children"])
    rows = []
    for c in NAMES.values():
        for family, (adults, workers, children) in FAMILIES.items():
            annual = {b: m * line[c] * thresholds.scale(adults, children)
                      for b, m in MULTIPLES.items()}
            annual[LIVING_WAGE] = pay.loc[(c, adults, workers, children), "annual_before_tax"]
            for benchmark, a in annual.items():
                rows.append({"county": c, "family": family, "benchmark": benchmark,
                             "annual_amount": a, "monthly_per_worker": a / 12 / workers,
                             "hourly_per_worker": thresholds.hourly(a, workers)})
    return tidy(pd.DataFrame(rows))


def adequacy_table(earn: pd.DataFrame, t: pd.DataFrame) -> pd.DataFrame:
    """Average QWI earnings as a percentage of each benchmark."""
    d = earn[["county", "industry", "ethnicity", "monthly_earnings"]].merge(
        t[["county", "family", "benchmark", "monthly_per_worker"]], on="county")
    d["earnings_pct_of_benchmark"] = 100 * d["monthly_earnings"] / d["monthly_per_worker"]
    return tidy(d)


def share_row(key: dict, g: pd.DataFrame, below: pd.Series) -> dict:
    share, moe = weighted_mean(100 * below, g)
    return {**key, "share_below_pct": share, "moe90": moe,
            "use_with_caution": len(g) < MIN_WORKERS or moe > MAX_MOE}


def wage_below(d: pd.DataFrame, t: pd.DataFrame) -> pd.DataFrame:
    """Share of workers whose hourly wage is below what each family needs.

    Pooled border counties compare each worker with their own county's threshold.
    """
    rows = []
    for (family, benchmark), x in t.groupby(["family", "benchmark"]):
        line = d["county"].map(x.set_index(x["county"].astype(str))["hourly_per_worker"])
        for key, g in cells(d.assign(line=line)):
            rows.append(share_row({**key, "family": family,
                                   "benchmark": benchmark}, g,
                                  g["hourly_wage"] < g["line"]))
    return tidy(pd.DataFrame(rows))


def household_below(d: pd.DataFrame) -> pd.DataFrame:
    """Share of workers whose household income is below its own threshold."""
    rows = []
    for key, g in cells(d[d["income_to_threshold"].notna()]):
        for benchmark, m in MULTIPLES.items():
            rows.append(share_row({**key, "benchmark": benchmark}, g, g["income_to_threshold"] < m))
    return tidy(pd.DataFrame(rows))


def main() -> None:
    q, private, sub = (pd.read_csv(CLEAN / f"qwi_{n}.csv", dtype={"industry": str})
                       for n in ("sector", "sector_private", "subsector"))
    acs = pd.read_pickle(CLEAN / "acs_workers.pkl")
    budget = living_wage.budgets()
    earn, needs = earnings_table(q), benchmark_table(budget)
    tables = {
        "1_earnings_by_ethnicity": earn,
        "2_subsectors": subsector_table(sub),
        "3_gap_decomposition": gap_decomposition(q),
        "4_acs_wages_households": acs_profile(acs),
        "5_household_types": household_types(acs),
        "6_qwi_vs_qcew": qcew_check(private),
        "7_benchmarks": needs,
        "8_earnings_vs_benchmarks": adequacy_table(earn, needs),
        "9_workers_paid_below": wage_below(acs, needs),
        "10_households_below": household_below(acs),
        "11_living_wage_budget": tidy(budget),
        "12_wage_gap_controls": gap.gap_table(acs),
    }
    for name in ("13_yearly_earnings_gap", "14_yearly_wage_gap", "15_change_in_wage_gap",
                 "16_yearly_source_check"):  # from the yearly step
        tables[name] = pd.read_csv(TABLES / f"{name}.csv")
    tables |= pay.build(acs, prices())
    TABLES.mkdir(parents=True, exist_ok=True)
    for name, t in tables.items():
        t.round(3).to_csv(TABLES / f"{name}.csv", index=False)
        print(f"  {name}: {len(t)} rows")
    with pd.ExcelWriter(TABLES / "all_tables.xlsx") as x:
        for name, t in tables.items():
            t.round(3).to_excel(x, sheet_name=name, index=False, freeze_panes=(1, 0))
