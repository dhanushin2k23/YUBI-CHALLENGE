import math
from datetime import date, timedelta

import pytest

from bondpricer import Bond, DayCount, ZeroCurve, price_from_curve, price_from_yield, risk_measures, yield_from_clean_price
from bondpricer.benchmark import make_bonds
from bondpricer.demand import estimate_elasticity
from bondpricer.schedule import coupon_dates

D = date


# ---- day counts (hand-computed references) ----
def test_30_360_bond_basis():
    assert DayCount.D30_360.days(D(2024, 1, 31), D(2024, 3, 31)) == 60
    assert DayCount.D30_360.days(D(2024, 1, 30), D(2024, 3, 31)) == 60
    assert DayCount.D30_360.days(D(2024, 1, 15), D(2024, 3, 31)) == 76   # D2=31, D1=15 -> stays 31

def test_30e_360():
    assert DayCount.D30E_360.days(D(2024, 1, 15), D(2024, 3, 31)) == 75

def test_act_conventions():
    assert DayCount.ACT_360.days(D(2024, 1, 1), D(2025, 1, 1)) == 366
    assert DayCount.ACT_365F.yearfrac(D(2024, 1, 1), D(2025, 1, 1)) == pytest.approx(366 / 365)

def test_act_act_isda_leap_split():
    assert DayCount.ACT_ACT.yearfrac(D(2023, 7, 1), D(2024, 7, 1)) == pytest.approx(184 / 365 + 182 / 366)
    assert DayCount.ACT_ACT.yearfrac(D(2024, 1, 1), D(2025, 1, 1)) == pytest.approx(1.0)


# ---- schedule ----
def test_eom_schedule_no_drift():
    ds = coupon_dates(D(2025, 2, 28), D(2023, 2, 28), 2, True)
    assert ds == (D(2023, 2, 28), D(2023, 8, 31), D(2024, 2, 29), D(2024, 8, 31), D(2025, 2, 28))

def test_non_eom_clamps_from_anchor():
    ds = coupon_dates(D(2025, 3, 30), D(2024, 3, 30), 2, True)  # Mar 30 is not EOM
    assert ds == (D(2024, 3, 30), D(2024, 9, 30), D(2025, 3, 30))
    ds = coupon_dates(D(2025, 8, 30), D(2024, 8, 30), 2, True)
    assert ds[1] == D(2025, 2, 28) and ds[0] == D(2024, 8, 30)   # clamped Feb, anchor restores Aug 30

def test_schedule_invariants():
    for b, _, _ in make_bonds(300):
        ds = coupon_dates(b.maturity, b.issue, b.freq, b.eom)
        assert ds[-1] == b.maturity and ds[0] <= b.issue
        assert all(x < y for x, y in zip(ds, ds[1:]))


# ---- pricing invariants ----
@pytest.mark.parametrize("dc", list(DayCount))
@pytest.mark.parametrize("freq", [1, 2, 4, 12])
def test_par_bond_on_coupon_date(dc, freq):
    b = Bond(D(2020, 6, 15), D(2030, 6, 15), 0.06, freq, dc)
    q = price_from_yield(b, D(2024, 6, 15), 0.06)
    assert q.clean == pytest.approx(100.0, abs=1e-9) and q.accrued == 0.0

def test_zero_coupon_closed_form():
    b = Bond(D(2025, 1, 15), D(2030, 1, 15), 0.0, 2, DayCount.D30_360)
    q = price_from_yield(b, D(2025, 1, 15), 0.08)
    assert q.dirty == pytest.approx(100 / 1.04 ** 10, rel=1e-12)

def test_known_value_midperiod():
    # settle mid-period: 30/360 accrual = 90/180 = 0.5 of a 3.0 coupon
    b = Bond(D(2020, 1, 15), D(2030, 1, 15), 0.06, 2, DayCount.D30_360)
    q = price_from_yield(b, D(2024, 4, 15), 0.05)
    assert q.accrued == pytest.approx(1.5, abs=1e-12)
    assert q.dirty - q.accrued == pytest.approx(q.clean)

def test_price_monotone_decreasing_in_yield():
    b = Bond(D(2020, 1, 15), D(2035, 1, 15), 0.07, 2, DayCount.ACT_ACT)
    ys = [-0.02 + 0.005 * i for i in range(60)]
    ps = [price_from_yield(b, D(2024, 3, 3), y).clean for y in ys]
    assert all(p1 > p2 for p1, p2 in zip(ps, ps[1:]))

def test_accrued_monotone_and_bounded_within_period():
    b = Bond(D(2020, 1, 15), D(2030, 1, 15), 0.06, 2, DayCount.ACT_ACT)
    prev, d = -1.0, D(2024, 1, 15)
    while d < D(2024, 7, 15):
        a = price_from_yield(b, d, 0.05).accrued
        assert prev < a < 3.0 + 1e-12 or a == 0.0
        prev, d = a, d + timedelta(days=7)

def test_yield_roundtrip_randomised():
    worst = 0.0
    for b, s, y in make_bonds(1500, seed=11):
        clean = price_from_yield(b, s, y).clean
        worst = max(worst, abs(yield_from_clean_price(b, s, clean) - y))
    assert worst < 1e-9

def test_negative_yield_roundtrip():
    b = Bond(D(2020, 1, 15), D(2030, 1, 15), 0.01, 2)
    q = price_from_yield(b, D(2024, 1, 15), -0.01)
    assert yield_from_clean_price(b, D(2024, 1, 15), q.clean) == pytest.approx(-0.01, abs=1e-10)

def test_determinism_bitwise():
    b = Bond(D(2020, 1, 15), D(2030, 1, 15), 0.0725, 2, DayCount.ACT_365F)
    r = {price_from_yield(b, D(2024, 5, 5), 0.0613) for _ in range(50)}
    assert len(r) == 1

def test_duration_matches_finite_difference():
    b = Bond(D(2020, 1, 15), D(2032, 1, 15), 0.065, 2, DayCount.D30_360)
    s, y, h = D(2024, 4, 20), 0.07, 1e-5
    up, dn = price_from_yield(b, s, y + h).dirty, price_from_yield(b, s, y - h).dirty
    mid = price_from_yield(b, s, y).dirty
    r = risk_measures(b, s, y)
    assert r.modified == pytest.approx(-(up - dn) / (2 * h) / mid, rel=1e-6)
    assert r.convexity == pytest.approx((up + dn - 2 * mid) / (h * h) / mid, rel=1e-4)
    assert r.dv01 == pytest.approx(r.modified * mid * 1e-4, rel=1e-12)


# ---- market data ----
def test_flat_curve_matches_continuous_discounting():
    b = Bond(D(2020, 1, 15), D(2027, 1, 15), 0.05, 2, DayCount.D30_360)
    s = D(2024, 1, 15)
    c = ZeroCurve((1.0, 10.0), (0.04, 0.04))
    expect = sum(((2.5 + (100 if i == 5 else 0)) * math.exp(-0.04 * (d - s).days / 365))
                 for i, d in enumerate(coupon_dates(b.maturity, b.issue, 2)[-6:]))
    assert price_from_curve(b, s, c).dirty == pytest.approx(expect, rel=1e-12)

def test_curve_interp_and_validation():
    c = ZeroCurve((1.0, 3.0), (0.02, 0.04))
    assert c.rate(2.0) == pytest.approx(0.03) and c.rate(0.1) == 0.02 and c.rate(9) == 0.04
    with pytest.raises(ValueError):
        ZeroCurve((2.0, 1.0), (0.1, 0.1))


# ---- adversarial / edge inputs ----
def test_rejects_bad_inputs():
    b = Bond(D(2020, 1, 15), D(2030, 1, 15), 0.06, 2)
    with pytest.raises(ValueError): price_from_yield(b, D(2030, 1, 15), 0.05)
    with pytest.raises(ValueError): price_from_yield(b, D(2019, 1, 1), 0.05)
    with pytest.raises(ValueError): yield_from_clean_price(b, D(2024, 1, 15), -5)
    with pytest.raises(ValueError): Bond(D(2020, 1, 15), D(2030, 1, 15), 0.06, 5)
    with pytest.raises(ValueError): Bond(D(2030, 1, 15), D(2020, 1, 15), 0.06, 2)
    with pytest.raises(ValueError): Bond(D(2020, 1, 15), D(2030, 1, 15), 1.5, 2)

def test_last_day_before_maturity_and_leap_day_settle():
    b = Bond(D(2020, 1, 31), D(2025, 1, 31), 0.06, 2, DayCount.ACT_ACT)
    q = price_from_yield(b, D(2025, 1, 30), 0.06)
    assert 100 < q.dirty < 103.1
    assert price_from_yield(b, D(2024, 2, 29), 0.06).accrued > 0

def test_extreme_yields():
    b = Bond(D(2020, 1, 15), D(2030, 1, 15), 0.06, 2)
    assert price_from_yield(b, D(2024, 1, 15), 5.0).clean > 0
    with pytest.raises(ValueError): price_from_yield(b, D(2024, 1, 15), -3.0)


# ---- elasticity ----
def test_elasticity_recovers_truth():
    ps = [90, 95, 100, 105, 110]
    e, a, r2 = estimate_elasticity(ps, [3e5 * p ** -2.0 for p in ps])
    assert e == pytest.approx(-2.0) and a == pytest.approx(3e5) and r2 == pytest.approx(1.0)
    with pytest.raises(ValueError): estimate_elasticity([100, 100], [1, 2])
