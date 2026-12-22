"""Results that both the figures and the shared workbook show, from the output tables."""
import pandas as pd

from .config import FAMILIES, LIVING_WAGE, NAMES, TABLES

MAIN_FAMILY = "2 adults (both working), 2 children"
# Sectors with more than 10,000 jobs in El Paso, with short names.
SHOWN = {"23": "Construction", "31-33": "Manufacturing", "42": "Wholesale trade",
         "44-45": "Retail", "48-49": "Transportation and warehousing",
         "54": "Professional services", "56": "Administrative and support",
         "61": "Education", "62": "Health care and social assistance",
         "72": "Hotels and restaurants", "92": "Public administration"}
STEPS = {"0. none": "No controls", "1. industry": "+ industry",
         "2. + age, sex, full-time": "+ age, sex, full-time",
         "3. + education": "+ education",
         "4. + birthplace, citizenship, English": "+ birthplace, citizenship, English",
         "5. + occupation": "+ occupation"}


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(TABLES / f"{name}.csv", dtype={"industry": str})


def county_earnings() -> pd.DataFrame:
    """Average monthly pay of full-time workers in all industries, by county (ACS)."""
    return read("18_survey_gap_split").set_index("county").loc[list(NAMES.values())]


def by_group(d: pd.DataFrame, index: list, values: list) -> pd.DataFrame:
    """One row per cell, with Hispanic and non-Hispanic values side by side."""
    w = d.pivot(index=index, columns="ethnicity", values=values)
    w.columns = [f"{v} {'h' if e == 'Hispanic' else 'n'}" for v, e in w.columns]
    return w.infer_objects()


def industry_earnings() -> pd.DataFrame:
    """Average monthly pay of full-time workers by county and industry (ACS)."""
    d = read("17_survey_earnings")
    w = by_group(d[d["industry"] != "00"], ["county", "industry", "industry_name"],
                 ["monthly_earnings", "monthly_earnings_price_adjusted", "small_sample"])
    w["gap_pct"] = 100 * (1 - w["monthly_earnings h"] / w["monthly_earnings n"])
    return w


def below_living_wage(benchmark: str = LIVING_WAGE) -> pd.DataFrame:
    """Share of full-time, year-round workers paid below a benchmark, main family."""
    d = read("9_workers_paid_below")
    d = d[(d["sample"] == "full-time, year-round") & (d["family"] == MAIN_FAMILY)
          & (d["benchmark"] == benchmark)]
    return by_group(d, ["county", "industry", "industry_name"],
                    ["share_below_pct", "moe90", "workers_in_sample", "use_with_caution"])


def households_below(benchmark: str = "2x poverty threshold") -> pd.DataFrame:
    """Share of full-time, year-round workers in households below a poverty line.

    Each household is compared with the line for its own size, tenure and metro.
    """
    d = read("10_households_below")
    d = d[(d["sample"] == "full-time, year-round") & (d["benchmark"] == benchmark)]
    return by_group(d, ["county", "industry", "industry_name"],
                    ["share_below_pct", "moe90", "workers_in_sample", "use_with_caution"])


def wage_gap(value: str = "gap_pct") -> pd.DataFrame:
    """Gap (as % less) or its margin of error, by county and set of controls."""
    d = read("12_wage_gap_controls")
    d = d[d["industry_name"] == "All industries"]
    w = d.pivot(index="county", columns="controls", values=value)[list(STEPS)]
    w = w.loc[list(NAMES.values()) + ["All 14 counties"]].rename(columns=STEPS)
    return -w if value == "gap_pct" else w


def benchmarks() -> pd.DataFrame:
    """Hourly pay each worker needs, by county and family."""
    d = read("7_benchmarks")
    w = d.pivot(index=["county", "family"], columns="benchmark", values="hourly_per_worker")
    return w.reindex(pd.MultiIndex.from_product([NAMES.values(), FAMILIES],
                                                names=["county", "family"]))
