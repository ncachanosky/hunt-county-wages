"""Hispanic hourly wage gap in the ACS, adding controls step by step.

Each estimate is the coefficient on Hispanic in a weighted regression of the log
hourly wage, shown as a percentage. Workers aged 18 to 64. What remains after the
controls is an unexplained gap, not a measure of discrimination.
"""
import numpy as np
import pandas as pd

from .acs import REPLICATES
from .config import INDUSTRIES, MAX_MOE, MIN_WORKERS, NAMES

STEPS = ["0. none", "1. industry", "2. + age, sex, full-time", "3. + education",
         "4. + birthplace, citizenship, English", "5. + occupation"]


def dummies(s: pd.Series) -> pd.DataFrame:
    return pd.get_dummies(s, drop_first=True, dtype=float)


def design(d: pd.DataFrame) -> tuple:
    """Regressors for the last step, and how many columns each step uses."""
    # Less than high school, high school, some college or associate, bachelor's, higher
    education = pd.cut(d["SCHL"], [0, 15, 17, 20, 21, 24]).cat.codes
    blocks = [
        [pd.Series(1.0, d.index), (d["ethnicity"] == "Hispanic").astype(float)],
        [dummies(d["industry"])],
        [d["AGEP"], d["AGEP"] ** 2 / 100, (d["SEX"] == 2).astype(float),
         d["full_time"].astype(float)],
        [dummies(education)],
        [(d["NATIVITY"] == 2).astype(float), (d["CIT"] == 5).astype(float),
         dummies(d["ENG"].fillna(0))],
        [dummies(d["SOCP"].str[:2])],
    ]
    blocks = [pd.concat(b, axis=1).to_numpy(float) for b in blocks]
    return np.hstack(blocks), np.cumsum([b.shape[1] for b in blocks])


def estimate(d: pd.DataFrame, x: np.ndarray) -> tuple:
    """Percentage gap and 90% margin of error from the replicate weights."""
    y, b = np.log(d["hourly_wage"].to_numpy()), []
    for w in d[["PWGTP"] + REPLICATES].to_numpy(float).T:
        xw = x * w[:, None]
        b.append(np.linalg.lstsq(xw.T @ x, xw.T @ y, rcond=None)[0][1])
    b = np.array(b)
    se = np.sqrt(4 / 80 * ((b[1:] - b[0]) ** 2).sum())
    return 100 * (np.exp(b[0]) - 1), 100 * np.exp(b[0]) * 1.645 * se


def gap_table(d: pd.DataFrame) -> pd.DataFrame:
    """Gap for all counties together, each county, and El Paso by industry."""
    d = d[d["AGEP"].between(18, 64)].reset_index(drop=True)
    ep = d["county"] == "El Paso"
    samples = [("All 14 counties", "All industries", d)]
    samples += [("All 14 counties", n, d[d["industry"] == i]) for i, n in INDUSTRIES.items()]
    samples += [(c, "All industries", d[d["county"] == c]) for c in NAMES.values()]
    samples += [("El Paso", n, d[ep & (d["industry"] == i)]) for i, n in INDUSTRIES.items()]
    rows = []
    for county, industry, g in samples:
        x, ends = design(g)
        smaller = int(g["ethnicity"].value_counts().min())
        for step, end in zip(STEPS, ends):
            gap, moe = estimate(g, x[:, :end])
            rows.append({"county": county, "industry_name": industry, "controls": step,
                         "gap_pct": gap, "moe90": moe, "workers_in_sample": len(g),
                         "workers_in_smaller_group": smaller,
                         "use_with_caution": smaller < MIN_WORKERS or moe > MAX_MOE})
    return pd.DataFrame(rows)
