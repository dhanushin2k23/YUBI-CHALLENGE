"""Deterministic bond pricing: street-convention yield pricing, curve pricing, risk, yield solver.

Convention (per 100 face): with settlement S in coupon period [P, N), accrual fraction a = DC(P,S)/DC(P,N),
w = 1 - a, n remaining coupons, periodic coupon c/f:
    dirty(y) = sum_{k=0}^{n-1} CF_k * (1 + y/f)^-(w+k),   clean = dirty - a * c/f * 100
"""
from __future__ import annotations
import math
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date

from .curve import ZeroCurve
from .daycount import DayCount
from .schedule import coupon_dates


@dataclass(frozen=True)
class Bond:
    issue: date
    maturity: date
    coupon: float                 # annual rate as decimal, 0.075 = 7.5%
    freq: int = 2
    daycount: DayCount = DayCount.D30_360
    redemption: float = 100.0
    eom: bool = True

    def __post_init__(self):
        if not (0.0 <= self.coupon < 1.0):
            raise ValueError("coupon must be in [0, 1)")
        if self.redemption <= 0:
            raise ValueError("redemption must be positive")
        coupon_dates(self.maturity, self.issue, self.freq, self.eom)  # validates freq / dates


@dataclass(frozen=True)
class Quote:
    clean: float
    dirty: float
    accrued: float


@dataclass(frozen=True)
class Risk:
    macaulay: float
    modified: float
    convexity: float
    dv01: float   # price change per 1bp, per 100 face


def _context(bond: Bond, settle: date):
    dates = coupon_dates(bond.maturity, bond.issue, bond.freq, bond.eom)
    if settle < bond.issue:
        raise ValueError("settlement before issue")
    if settle >= bond.maturity:
        raise ValueError("settlement on/after maturity")
    idx = bisect_right(dates, settle)          # first coupon date strictly after settle
    prev, nxt = dates[idx - 1], dates[idx]
    a = bond.daycount.period_fraction(prev, settle, nxt)
    n = len(dates) - idx
    return dates, idx, a, n


def _cf(bond: Bond, k: int, n: int) -> float:
    c = bond.coupon * 100.0 / bond.freq
    return c + bond.redemption if k == n - 1 else c


def _dirty_from_yield(bond: Bond, w: float, n: int, y: float) -> float:
    f = bond.freq
    base = 1.0 + y / f
    if base <= 0.0:
        raise ValueError("yield too negative")
    v = 1.0 / base
    term = v ** w
    pv = 0.0
    for k in range(n):
        pv += _cf(bond, k, n) * term
        term *= v
    return pv


def price_from_yield(bond: Bond, settle: date, y: float) -> Quote:
    _, _, a, n = _context(bond, settle)
    accrued = a * bond.coupon * 100.0 / bond.freq
    dirty = _dirty_from_yield(bond, 1.0 - a, n, y)
    return Quote(clean=dirty - accrued, dirty=dirty, accrued=accrued)


def risk_measures(bond: Bond, settle: date, y: float) -> Risk:
    _, _, a, n = _context(bond, settle)
    f, w = bond.freq, 1.0 - a
    v = 1.0 / (1.0 + y / f)
    p = d1 = d2 = 0.0
    for k in range(n):
        t = w + k
        cf = _cf(bond, k, n)
        vt = v ** t
        p += cf * vt
        d1 += cf * (-t / f) * vt * v
        d2 += cf * (t * (t + 1) / (f * f)) * vt * v * v
    mod = -d1 / p
    return Risk(macaulay=mod * (1 + y / f), modified=mod, convexity=d2 / p, dv01=-d1 * 1e-4)


def yield_from_clean_price(bond: Bond, settle: date, clean: float, tol: float = 1e-13) -> float:
    """Safeguarded Newton (bisection fallback). Price is strictly decreasing in y, so root is unique."""
    if clean <= 0:
        raise ValueError("clean price must be positive")
    _, _, a, n = _context(bond, settle)
    f, w = bond.freq, 1.0 - a
    target = clean + a * bond.coupon * 100.0 / f

    def val(y):
        return _dirty_from_yield(bond, w, n, y) - target

    lo, hi = -0.5, 1.0
    if val(lo) < 0:
        lo = -0.999 * f
        if val(lo) < 0:
            raise ValueError("price above attainable range")
    while val(hi) > 0:
        hi *= 2.0
        if hi > 1e4:
            raise ValueError("price below attainable range")
    y = max(lo, min(hi, bond.coupon if bond.coupon > 0 else 0.05))
    for _ in range(200):
        v = 1.0 / (1.0 + y / f)
        p = dp = 0.0
        for k in range(n):
            t = w + k
            cf = _cf(bond, k, n)
            vt = v ** t
            p += cf * vt
            dp += cf * (-t / f) * vt * v
        err = p - target
        if abs(err) < tol:
            return y
        if err > 0:
            lo = y
        else:
            hi = y
        step = y - err / dp
        y = step if lo < step < hi else 0.5 * (lo + hi)
        if hi - lo < 1e-15:
            return y
    return y


def price_from_curve(bond: Bond, settle: date, curve: ZeroCurve, spread: float = 0.0) -> Quote:
    dates, idx, a, n = _context(bond, settle)
    dirty = 0.0
    for k in range(n):
        t = (dates[idx + k] - settle).days / 365.0
        dirty += _cf(bond, k, n) * curve.df(t, spread)
    accrued = a * bond.coupon * 100.0 / bond.freq
    return Quote(clean=dirty - accrued, dirty=dirty, accrued=accrued)
