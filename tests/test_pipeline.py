"""Checks on the calculations, using small made-up inputs."""
import numpy as np
import pandas as pd
import pytest

from src import acs, qwi, tables, thresholds
from src.config import YEAR


def test_industry_codes():
    s = pd.Series(["23", "311M1", "3MS", "5411", "6111", "622M", "4411", None])
    assert acs.industry(s).tolist() == ["23", "31-33", "31-33", "54", "61", "62", "", ""]


def test_household_types():
    r = acs.household_type(pd.Series([1, 1, 2, 2, 3]), pd.Series([0, 2, 0, 1, 1]))
    assert r.tolist() == ["1 adult, no children", "1 adult, children",
                          "2 adults, no children", "2 adults, children", "3 or more adults"]


@pytest.mark.parametrize("adults,children,census", [
    # Renter thresholds that Census publishes for Alabama Nonmetro (base 33,536)
    (1, 1, 23454.01), (1, 2, 27844.27), (1, 3, 31954.87), (2, 2, 33536)])
def test_scale_matches_census(adults, children, census):
    assert 33536 * thresholds.scale(adults, children) == pytest.approx(census, abs=1)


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


def test_hourly_need_splits_between_workers():
    assert thresholds.hourly(41600, 1) == 20
    assert thresholds.hourly(41600, 2) == 10
