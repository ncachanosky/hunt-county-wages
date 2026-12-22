"""Official local thresholds: Census Supplemental Poverty Measure (SPM), by metro."""
import numpy as np
import pandas as pd

from .config import COUNTIES, HOURS_PER_YEAR, RAW, YEAR

TENURES = ["mortgage", "no mortgage", "renter"]


def scale(adults, children):
    """SPM equivalence scale, relative to two adults with two children.

    Source: Census SPM technical documentation. Works on numbers and arrays.
    """
    adults, children = np.asarray(adults, float), np.asarray(children, float)
    value = np.select(
        [(children == 0) & (adults == 1), (children == 0) & (adults == 2),
         (children > 0) & (adults == 1)],
        [1, 1.41, (adults + 0.8 + 0.5 * (children - 1)) ** 0.7],
        (adults + 0.5 * children) ** 0.7)
    return value / 3 ** 0.7


def base() -> pd.DataFrame:
    """Annual threshold for two adults and two children, by county and tenure."""
    d = pd.read_excel(RAW / "spm_thresholds.xlsx", sheet_name=f"Thresholds {YEAR}",
                      header=None, usecols="A:F")
    d = d[pd.to_numeric(d[0], errors="coerce").notna()]
    d = d.assign(cbsa=d[0].astype(int).astype(str)).set_index("cbsa")[[3, 4, 5]]
    d.columns = TENURES
    return pd.DataFrame({name: d.loc[cbsa] for name, cbsa in COUNTIES.values()}).T.astype(float)


def hourly(annual, workers):
    """Hourly pay each full-time worker needs to reach an annual amount."""
    return annual / (HOURS_PER_YEAR * workers)
