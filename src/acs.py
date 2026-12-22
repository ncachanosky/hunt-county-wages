"""Clean the ACS 5-year microdata (PUMS) to one row per wage and salary worker."""
import zipfile

import numpy as np
import pandas as pd

from .config import CLEAN, CPI_ACS, CPI_MIT, HOURLY_RANGE, NAMES, RAW

REPLICATES = [f"PWGTP{i}" for i in range(1, 81)]


def puma_to_county() -> dict:
    """Map 2020 PUMAs to study counties; fail if one crosses a county line."""
    p = pd.read_csv(RAW / "tract_to_puma.txt", dtype=str, encoding="utf-8-sig")
    p = p[p["STATEFP"] == "48"]
    fips = "48" + p["COUNTYFP"]
    pumas = p.loc[fips.isin(NAMES), "PUMA5CE"].unique()
    pairs = p.assign(fips=fips)[p["PUMA5CE"].isin(pumas)]
    assert (pairs.groupby("PUMA5CE")["fips"].nunique() == 1).all()
    return pairs.drop_duplicates("PUMA5CE").set_index("PUMA5CE")["fips"].map(NAMES).to_dict()


def industry(naicsp: pd.Series) -> pd.Series:
    """Study industry from the ACS NAICS code; empty when outside the study."""
    s = naicsp.fillna("").str.strip()
    two = s.str[:2]
    return pd.Series(np.select(
        [two == "23", s.str[:1] == "3", two == "54", two == "61", two == "62"],
        ["23", "31-33", "54", "61", "62"], ""), index=s.index)


def family_type(adults, workers, children) -> str:
    """MIT family type from household counts; 'other' has no MIT equivalent."""
    if adults not in (1, 2) or not 1 <= workers <= adults:
        return "other"
    return f"{adults}A{workers}W{min(children, 3)}C"


def main() -> None:
    county = puma_to_county()
    cols = ["SERIALNO", "PUMA", "PWGTP", "ADJINC", "AGEP", "COW", "WAGP", "WKHP",
            "WKWN", "HISP", "NAICSP", "RELSHIPP", "PERNP"] + REPLICATES
    text = {"SERIALNO": str, "PUMA": str, "NAICSP": str}
    with zipfile.ZipFile(RAW / "acs_persons.zip") as z:
        name = next(n for n in z.namelist() if n.startswith("psam_p"))
        parts = []
        for c in pd.read_csv(z.open(name), usecols=cols, dtype=text, chunksize=200_000):
            c["county"] = c["PUMA"].str.zfill(5).map(county)
            parts.append(c[c["county"].notna()])
    d = pd.concat(parts, ignore_index=True)

    # Household composition, counted over everyone in the household.
    # RELSHIPP 37 and 38 are group quarters, which are not households.
    d["adult"] = d["AGEP"] >= 18
    d["earner"] = d["adult"] & (d["PERNP"] > 0)
    h = d.groupby("SERIALNO").agg(household_size=("AGEP", "size"), adults=("adult", "sum"),
                                  earners=("earner", "sum"))
    d = d.join(h, on="SERIALNO")
    kids = d["household_size"] - d["adults"]
    d["family_type"] = [family_type(*x) for x in zip(d["adults"], d["earners"], kids)]
    d.loc[d["RELSHIPP"].isin([37, 38]), ["family_type", "household_size"]] = ["other", np.nan]

    # Employees (private, nonprofit, government) aged 16+ with positive wages.
    d["industry"] = industry(d["NAICSP"])
    d = d[(d["AGEP"] >= 16) & d["COW"].between(1, 5) & (d["WAGP"] > 0)
          & (d["WKHP"] > 0) & (d["WKWN"] > 0) & (d["industry"] != "")].copy()

    # ADJINC puts wages in 2024 dollars; the CPI step matches MIT's dollars.
    real = d["WAGP"] * d["ADJINC"] / 1e6 * CPI_MIT / CPI_ACS
    d["hourly_wage"] = real / (d["WKHP"] * d["WKWN"])
    kept = d["hourly_wage"].between(*HOURLY_RANGE)
    print(f"  {len(d):,} workers; {(~kept).mean():.1%} dropped for implausible hourly wages")
    d = d[kept]
    d["ethnicity"] = np.where(d["HISP"] > 1, "Hispanic", "Not Hispanic")
    d["full_time"] = (d["WKHP"] >= 35) & (d["WKWN"] >= 50)
    CLEAN.mkdir(parents=True, exist_ok=True)
    d[["county", "industry", "ethnicity", "full_time", "hourly_wage", "household_size",
       "family_type", "PWGTP"] + REPLICATES].to_pickle(CLEAN / "acs_workers.pkl")
