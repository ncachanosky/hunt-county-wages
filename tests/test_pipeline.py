"""Checks on the calculations, using small made-up inputs."""
import numpy as np
import pandas as pd
import pytest

from src import acs, gap, living_wage, pay, qwi, tables, thresholds, yearly
from src.config import YEAR


def test_industry_codes():
    s = pd.Series(["23", "311M1", "3MS", "5411", "6111", "622M", "4411", "4MS", "493", "5613", "722Z", "5241", "92811P1", "9281P", None])
    assert acs.industry(s).tolist() == ["23", "31-33", "31-33", "54", "61", "62",
                                        "44-45", "44-45", "48-49", "56", "72", "52", "", "92", ""]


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


def test_tax_single_worker():
    # Taxable 24,250: 1,192.50 + 1,479.00 income tax, plus 3,060 payroll tax
    assert living_wage.net_tax(40000, 1, 0, 0) == pytest.approx(5731.5)


def test_tax_single_parent_with_credits():
    # Income tax 4,505 less child care credit 1,200 and Child Tax Credit 4,400
    # (1,095 refunded); above the earned income credit range; payroll tax 4,896
    assert living_wage.net_tax(64000, 1, 2, 14000) == pytest.approx(3801)


@pytest.mark.parametrize("wages,adults,children,credit", [
    (15000, 1, 1, 4328), (50434, 1, 1, 0), (57310, 1, 2, 0), (68675, 2, 3, 0)])
def test_earned_income_credit_matches_irs_limits(wages, adults, children, credit):
    rate_in, most, rate_out, start, joint = living_wage.EITC[children]
    start = joint if adults == 2 else start
    got = max(0, min(rate_in * wages, most) - rate_out * max(0, wages - start))
    assert got == pytest.approx(credit, abs=1)


def test_gross_pay_covers_the_budget():
    gross = living_wage.gross_needed(50000, 7913, 1, 2, 14000)
    wages = gross - 7913
    assert wages - living_wage.net_tax(wages, 1, 2, 14000) == pytest.approx(50000, abs=1)


def test_gap_recovers_a_known_difference():
    rng = np.random.default_rng(1)
    n = 4000
    d = pd.DataFrame({
        "ethnicity": np.where(np.arange(n) % 2, "Hispanic", "Not Hispanic"),
        "industry": rng.choice(["23", "54"], n), "AGEP": rng.integers(18, 65, n),
        "SEX": rng.integers(1, 3, n), "SCHL": rng.choice([12, 16, 19, 21, 23], n),
        "NATIVITY": rng.integers(1, 3, n), "CIT": rng.integers(1, 6, n),
        "ENG": np.nan, "SOCP": rng.choice(["11", "47"], n), "full_time": True})
    d["hourly_wage"] = np.exp(3 + 0.01 * d["AGEP"] - 0.2 * (d["ethnicity"] == "Hispanic"))
    d[["PWGTP"] + acs.REPLICATES] = 1.0
    x, ends = gap.design(d.assign(full_time=rng.random(n) > .3))
    assert gap.estimate(d, x[:, :ends[3]])[0] == pytest.approx(100 * (np.exp(-.2) - 1), abs=.1)


def test_weeks_worked_agree_in_old_and_new_files():
    new = yearly.weeks_worked(pd.DataFrame({"WKWN": [52, 50, 49, 44, 30, 20, 5, np.nan]}))
    old = yearly.weeks_worked(pd.DataFrame({"WKW": [1, 1, 2, 3, 4, 5, 6, np.nan]}))
    pd.testing.assert_series_equal(new, old, check_names=False)


def test_change_in_gap_combines_independent_years():
    years = [y for p in yearly.PERIODS.values() for y in p]
    t = pd.DataFrame({"area": "x", "controls": "0. none", "year": years,
                      "gap_pct": [-30.0] * 3 + [-20.0] * 3, "moe90": 3.0})
    row = yearly.change(t).iloc[0]
    assert row["change"] == pytest.approx(10)
    assert row["moe90"] == pytest.approx(3 * np.sqrt(6) / 3)


def test_survey_split_adds_up_and_has_no_error_when_weights_agree():
    d = pd.DataFrame([("El Paso", i, e, w, p) for i, e, w, p in [
        ("23", "Hispanic", 3, 3000), ("23", "Not Hispanic", 1, 4000),
        ("54", "Hispanic", 1, 6000), ("54", "Not Hispanic", 3, 8000)]],
        columns=["county", "industry", "ethnicity", "w", "monthly"])
    d = d.assign(full_time=True, annual_wage=12 * d["monthly"])
    d[pay.WEIGHTS] = np.repeat(d[["w"]].to_numpy(float), 81, axis=1)
    counties = pd.concat([d.assign(county=c) for c in pay.NAMES.values()], ignore_index=True)
    row = pay.split(counties).iloc[0]
    assert row["gap"] == pytest.approx(7000 - 3750)
    assert row["industry_mix"] + row["pay_within_industry"] == pytest.approx(row["gap"])
    assert row["industry_mix"] == pytest.approx(.5 * (7000 - 3500))
    assert row["gap_moe90"] == pytest.approx(0)
