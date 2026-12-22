"""Clean the Census Quarterly Workforce Indicators (QWI)."""
import gzip

import pandas as pd

from .config import BASE_YEAR, CLEAN, NAMES, RAW

ETHNICITY = {"A0": "All", "A1": "Not Hispanic", "A2": "Hispanic"}
KEEP = ["geography", "industry", "ethnicity", "year", "quarter",
        "Emp", "EmpS", "EarnS", "sEmp", "sEmpS", "sEarnS"]


def read(name: str) -> pd.DataFrame:
    """Read the study counties from a statewide file, for all races combined."""
    counties = {f.encode() for f in NAMES}
    rows = []
    with gzip.open(RAW / name, "rb") as f:
        header = f.readline().decode().strip().split(",")
        at = {c: header.index(c) for c in KEEP + ["race"]}
        for line in f:
            # Rows start "Q,U,C,48141,": test the county before parsing.
            if line[6:11] not in counties:
                continue
            v = line.decode().rstrip("\r\n").split(",")
            # Every year for all industries together, recent years for each industry
            recent = int(v[at["year"]]) >= BASE_YEAR
            if v[at["race"]] == "A0" and (recent or v[at["industry"]] == "00"):
                rows.append([v[at[c]] for c in KEEP])
    d = pd.DataFrame(rows, columns=KEEP)
    number = [c for c in KEEP if c not in ("geography", "industry", "ethnicity")]
    d[number] = d[number].apply(pd.to_numeric)
    d["county"] = d["geography"].map(NAMES)
    d["ethnicity"] = d["ethnicity"].map(ETHNICITY)
    return d


def annual(d: pd.DataFrame) -> pd.DataFrame:
    """Four-quarter averages. Years without four published quarters are dropped.

    employment: jobs at the start of the quarter (Emp).
    earnings: average monthly earnings in full-quarter jobs (EarnS), simple mean
    of the four quarters.
    """
    a = (d.groupby(["county", "industry", "ethnicity", "year"])
          .agg(employment=("Emp", "mean"), stable_employment=("EmpS", "mean"),
               monthly_earnings=("EarnS", "mean"), n=("EarnS", "count"),
               n_emp=("Emp", "count"))
          .reset_index())
    return a[(a["n"] == 4) & (a["n_emp"] == 4)].drop(columns=["n", "n_emp"])


def main() -> None:
    CLEAN.mkdir(parents=True, exist_ok=True)
    for level in ("sector", "sector_private", "subsector"):
        d = annual(read(f"qwi_{level}.csv.gz"))
        d[d["year"] >= BASE_YEAR].to_csv(CLEAN / f"qwi_{level}.csv", index=False)
        if level == "sector":
            d[d["industry"] == "00"].to_csv(CLEAN / "qwi_yearly.csv", index=False)
