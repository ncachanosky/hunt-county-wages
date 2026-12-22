"""Average pay by ethnicity in the ACS: full-time, year-round employees.

These tables carry the ethnic comparisons, because people report their own ethnicity in
the ACS while QWI imputes part of it (see "The gap over time" in the README).
Every estimate is computed with the main weight and the 80 replicate weights at once.
"""
import numpy as np
import pandas as pd

from .acs import REPLICATES
from .config import INDUSTRIES, MIN_WORKERS, NAMES

ALL = "00"  # all industries together, as in QWI
KEYS = ["county", "industry", "ethnicity"]
WEIGHTS = ["PWGTP"] + REPLICATES


def moe(x: np.ndarray) -> np.ndarray:
    """90% margin of error; the last axis holds the main estimate and 80 replicates."""
    return 1.645 * np.sqrt(4 / 80 * ((x[..., 1:] - x[..., :1]) ** 2).sum(axis=-1))


def totals(d: pd.DataFrame) -> tuple:
    """Weighted workers and monthly pay by cell, one column per weight, and sample size."""
    d = d[d["full_time"]]
    key = [d[k] for k in KEYS]
    workers = d[WEIGHTS].astype(float).groupby(key).sum()
    pay = d[WEIGHTS].mul(d["annual_wage"] / 12, axis=0).groupby(key).sum()
    return workers, pay, d.groupby(KEYS).size()


def earnings(d: pd.DataFrame, rpp: pd.Series) -> pd.DataFrame:
    """Average monthly pay in each cell, also at local prices."""
    d = pd.concat([d, d.assign(industry=ALL)], ignore_index=True)
    workers, pay, n = totals(d)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = pay.to_numpy() / workers.to_numpy()
    t = n.rename("workers_in_sample").reset_index()
    t.insert(3, "monthly_earnings", mean[:, 0])
    t.insert(4, "moe90", moe(mean))
    price = t["county"].map(rpp)
    t.insert(5, "monthly_earnings_price_adjusted", t["monthly_earnings"] / price * 100)
    t["small_sample"] = t["workers_in_sample"] < MIN_WORKERS
    t.insert(2, "industry_name", t["industry"].map({ALL: "All industries", **INDUSTRIES}))
    order = {c: i for i, c in enumerate(NAMES.values())}
    return t.sort_values(KEYS, key=lambda c: c.map(order) if c.name == "county" else c,
                         ignore_index=True)


def split(d: pd.DataFrame) -> pd.DataFrame:
    """Earnings gap by county, split into industry mix and pay within industries.

    Same accounting as tables.gap_decomposition, with margins of error.
    """
    workers, pay, _ = totals(d)
    rows = []
    for c in NAMES.values():
        w, p = ({e: t.loc[c].xs(e, level="ethnicity") for e in ("Hispanic", "Not Hispanic")}
                for t in (workers, pay))
        # Sectors where both groups have workers under every weight
        used = [i for i in w["Hispanic"].index.intersection(w["Not Hispanic"].index)
                if all((w[e].loc[i] > 0).all() for e in w)]
        w, p = ({e: t[e].loc[used].to_numpy() for e in t} for t in (w, p))
        mean = {e: p[e] / w[e] for e in w}
        share = {e: w[e] / w[e].sum(axis=0) for e in w}
        n, h = "Not Hispanic", "Hispanic"
        total = {e: (share[e] * mean[e]).sum(axis=0) for e in w}
        mix = ((share[n] - share[h]) * (mean[n] + mean[h]) / 2).sum(axis=0)
        within = ((mean[n] - mean[h]) * (share[n] + share[h]) / 2).sum(axis=0)
        pct = 100 * (1 - total[h] / total[n])
        rows.append({"county": c, "earnings_not_hispanic": total[n][0],
                     "earnings_hispanic": total[h][0], "gap": total[n][0] - total[h][0],
                     "gap_moe90": moe(total[n] - total[h]), "gap_pct": pct[0],
                     "gap_pct_moe90": moe(pct), "industry_mix": mix[0],
                     "industry_mix_moe90": moe(mix), "pay_within_industry": within[0],
                     "pay_within_industry_moe90": moe(within), "sectors_used": len(used)})
    return pd.DataFrame(rows)


def against_dallas(d: pd.DataFrame, rpp: pd.Series) -> pd.DataFrame:
    """Pay in El Paso relative to Dallas (%), as paid and at local prices."""
    d = d[d["county"].isin(["El Paso", "Dallas"])]
    d = pd.concat([d, d.assign(industry=ALL)], ignore_index=True)
    workers, pay, n = totals(d)
    rows = []
    for i, name in {ALL: "All industries", **INDUSTRIES}.items():
        for e in ("Hispanic", "Not Hispanic"):
            cells = [(c, i, e) for c in ("El Paso", "Dallas")]
            if not all(k in n.index for k in cells):
                continue
            with np.errstate(invalid="ignore", divide="ignore"):
                ep, da = (pay.loc[k].to_numpy() / workers.loc[k].to_numpy() for k in cells)
                paid = 100 * (ep / da - 1)
                real = 100 * (ep / da * rpp["Dallas"] / rpp["El Paso"] - 1)
            smaller = int(min(n[k] for k in cells))
            rows.append({"industry": i, "industry_name": name, "ethnicity": e,
                         "as_paid_pct": paid[0], "as_paid_moe90": moe(paid),
                         "price_adjusted_pct": real[0], "price_adjusted_moe90": moe(real),
                         "smaller_sample": smaller, "small_sample": smaller < MIN_WORKERS})
    return pd.DataFrame(rows)


def build(d: pd.DataFrame, rpp: pd.Series) -> dict:
    return {"17_survey_earnings": earnings(d, rpp), "18_survey_gap_split": split(d),
            "19_survey_el_paso_vs_dallas": against_dallas(d, rpp)}
