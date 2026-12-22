"""Clean the ACS 5-year microdata (PUMS) to one row per wage and salary worker."""
import zipfile

import numpy as np
import pandas as pd

from . import thresholds
from .config import (CLEAN, CPI_2024, CPI_2025, HOURLY_RANGE, INDUSTRIES, NAMES,
                     RAW, SECTOR)

REPLICATES = [f"PWGTP{i}" for i in range(1, 81)]
CONTROLS = ["SEX", "SCHL", "NATIVITY", "CIT", "ENG", "SOCP"]


def puma_to_county(name: str = "tract_to_puma.txt") -> dict:
    """Map PUMAs to study counties; fail if one crosses a county line."""
    p = pd.read_csv(RAW / name, dtype=str, encoding="utf-8-sig")
    p = p[p["STATEFP"] == "48"]
    fips = "48" + p["COUNTYFP"]
    pumas = p.loc[fips.isin(NAMES), "PUMA5CE"].unique()
    pairs = p.assign(fips=fips)[p["PUMA5CE"].isin(pumas)]
    assert (pairs.groupby("PUMA5CE")["fips"].nunique() == 1).all()
    return pairs.drop_duplicates("PUMA5CE").set_index("PUMA5CE")["fips"].map(NAMES).to_dict()


def industry(naicsp: pd.Series) -> pd.Series:
    """Study industry from the ACS NAICS code; empty when outside the study."""
    s = naicsp.fillna("").str.strip()
    # 3MS and 4MS are manufacturing and retail workers without a detailed code.
    two = s.str[:2].replace({"3M": "31", "4M": "44"}).replace(SECTOR)
    two = two.mask(s.str.startswith("92811"), "")  # active-duty military
    return two.where(two.isin(INDUSTRIES), "")


def household_type(adults, children) -> np.ndarray:
    """Household type from the number of adults (18+) and children."""
    one, two, kids = adults == 1, adults == 2, children > 0
    return np.select([one & ~kids, one & kids, two & ~kids, two & kids],
                     ["1 adult, no children", "1 adult, children",
                      "2 adults, no children", "2 adults, children"], "3 or more adults")


def main() -> None:
    county = puma_to_county()
    cols = ["SERIALNO", "PUMA", "PWGTP", "ADJINC", "AGEP", "COW", "WAGP", "WKHP",
            "WKWN", "HISP", "NAICSP"] + CONTROLS + REPLICATES
    text = {"SERIALNO": str, "PUMA": str, "NAICSP": str, "SOCP": str}
    with zipfile.ZipFile(RAW / "acs_persons.zip") as z:
        name = next(n for n in z.namelist() if n.startswith("psam_p"))
        parts = []
        for c in pd.read_csv(z.open(name), usecols=cols, dtype=text, chunksize=200_000):
            c["county"] = c["PUMA"].str.zfill(5).map(county)
            parts.append(c[c["county"].notna()])
    d = pd.concat(parts, ignore_index=True)

    # Household composition, counted over everyone in the household. Workers in
    # group quarters have no household income and stay out of household results.
    d["adult"] = d["AGEP"] >= 18
    d = d.join(d.groupby("SERIALNO").agg(household_size=("AGEP", "size"),
                                         adults=("adult", "sum")), on="SERIALNO")
    with zipfile.ZipFile(RAW / "acs_households.zip") as z:
        name = next(n for n in z.namelist() if n.startswith("psam_h"))
        h = pd.read_csv(z.open(name), usecols=["SERIALNO", "HINCP", "TEN"],
                        dtype={"SERIALNO": str})
    d = d.merge(h, on="SERIALNO", how="left", validate="m:1")
    d = d[d["AGEP"] >= 16].copy()
    children = d["household_size"] - d["adults"]
    d["household_type"] = household_type(d["adults"], children)

    # ADJINC puts amounts in 2024 dollars; the CPI step moves them to 2025.
    real = d["ADJINC"] / 1e6 * CPI_2025 / CPI_2024

    # Household income over the SPM threshold for its own size, tenure and metro.
    # TEN: 1 mortgage, 2 owned outright, 3 rented, 4 occupied without rent (as renter).
    tenure = d["TEN"].map(dict(zip([1, 2, 3, 4], thresholds.TENURES + ["renter"])))
    line = pd.Series(thresholds.base().stack().reindex(
        pd.MultiIndex.from_arrays([d["county"], tenure])).to_numpy(), index=d.index)
    line *= thresholds.scale(d["adults"].clip(lower=1), children)
    d["income_to_threshold"] = d["HINCP"] * real / line
    d.loc[d["HINCP"].isna(), ["household_size", "household_type"]] = [np.nan, None]

    # Employees (private, nonprofit, government) aged 16+ with positive wages.
    d["industry"] = industry(d["NAICSP"])
    d = d[d["COW"].between(1, 5) & (d["WAGP"] > 0)
          & (d["WKHP"] > 0) & (d["WKWN"] > 0) & (d["industry"] != "")].copy()

    d["annual_wage"] = d["WAGP"] * real[d.index]
    d["hourly_wage"] = d["annual_wage"] / (d["WKHP"] * d["WKWN"])
    kept = d["hourly_wage"].between(*HOURLY_RANGE)
    print(f"  {len(d):,} workers; {(~kept).mean():.1%} dropped for implausible hourly wages")
    d = d[kept]
    d["ethnicity"] = np.where(d["HISP"] > 1, "Hispanic", "Not Hispanic")
    d["full_time"] = (d["WKHP"] >= 35) & (d["WKWN"] >= 50)
    CLEAN.mkdir(parents=True, exist_ok=True)
    d[["county", "industry", "ethnicity", "full_time", "hourly_wage", "annual_wage", "COW", "household_size",
       "household_type", "income_to_threshold", "AGEP", "PWGTP"] + CONTROLS + REPLICATES].to_pickle(CLEAN / "acs_workers.pkl")
