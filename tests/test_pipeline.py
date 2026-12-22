"""Checks on the calculations, using small made-up inputs."""
import numpy as np
import pandas as pd
import pytest

from src import acs, qwi, tables
from src.config import HOURS_PER_MONTH, YEAR


def test_industry_codes():
    s = pd.Series(["23", "311M1", "3MS", "5411", "6111", "622M", "4411", None])
    assert acs.industry(s).tolist() == ["23", "31-33", "31-33", "54", "61", "62", "", ""]


@pytest.mark.parametrize("counts,expected", [
    ((1, 1, 2), "1A1W2C"), ((2, 1, 5), "2A1W3C"), ((2, 2, 0), "2A2W0C"),
    ((3, 2, 0), "other"), ((1, 0, 1), "other")])
def test_family_type(counts, expected):
    assert acs.family_type(*counts) == expected


def test_annual_needs_four_published_quarters():
    d = pd.DataFrame({"county": "El Paso", "industry": ["23"] * 4 + ["54"] * 4,
                      "ethnicity": "All", "year": YEAR, "Emp": 10.0, "EmpS": 8.0,
                      "EarnS": [1, 2, 3, 4, 1, 2, 3, np.nan]})
    a = qwi.annual(d)
    assert a["industry"].tolist() == ["23"]
    assert a["monthly_earnings"].iloc[0] == 2.5


def test_decomposition_adds_up():
    d = pd.DataFrame({
        "county": "El Paso", "year": YEAR,
        "industry": ["00", "00", "23", "23", "54", "54"],
        "ethnicity": ["Not Hispanic", "Hispanic"] * 3,
        "monthly_earnings": [0, 0, 5000, 4000, 9000, 7000],
        "stable_employment": [0, 0, 20, 60, 80, 40]})
    r = tables.gap_decomposition(d).iloc[0]
    assert r["gap"] == pytest.approx((.2 * 5000 + .8 * 9000) - (.6 * 4000 + .4 * 7000))
    assert r["industry_mix"] + r["pay_within_industry"] == pytest.approx(r["gap"])


def test_replicate_error_is_zero_when_weights_agree():
    d = pd.DataFrame(1.0, index=range(4), columns=["PWGTP"] + acs.REPLICATES)
    assert tables.weighted_mean(pd.Series([0, 0, 100, 100]), d) == (50, 0)


def test_monthly_hours_match_mit_full_time_year():
    assert HOURS_PER_MONTH * 12 == pytest.approx(2080)
