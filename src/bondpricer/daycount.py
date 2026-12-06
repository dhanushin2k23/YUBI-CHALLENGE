"""Day-count conventions. All integer day arithmetic; floats only at the final division."""
from __future__ import annotations
import calendar
from datetime import date
from enum import Enum


class DayCount(str, Enum):
    D30_360 = "30/360"        # Bond basis (ISDA 30/360)
    D30E_360 = "30E/360"      # Eurobond basis
    ACT_360 = "ACT/360"
    ACT_365F = "ACT/365F"
    ACT_ACT = "ACT/ACT"       # ICMA-style actual-days ratio within a coupon period

    def days(self, d1: date, d2: date) -> int:
        if self in (DayCount.D30_360, DayCount.D30E_360):
            return _days_30_360(d1, d2, eurobond=self is DayCount.D30E_360)
        return (d2 - d1).days

    def year_basis(self) -> int:
        return {DayCount.D30_360: 360, DayCount.D30E_360: 360, DayCount.ACT_360: 360,
                DayCount.ACT_365F: 365}.get(self, 365)

    def yearfrac(self, d1: date, d2: date) -> float:
        if self is DayCount.ACT_ACT:
            return _yf_act_act_isda(d1, d2)
        return self.days(d1, d2) / self.year_basis()

    def period_fraction(self, start: date, mid: date, end: date) -> float:
        """Fraction of coupon period [start,end] elapsed at `mid` (accrual fraction)."""
        denom = self.days(start, end)
        if denom <= 0:
            raise ValueError("empty coupon period")
        return self.days(start, mid) / denom


def _days_30_360(d1: date, d2: date, eurobond: bool) -> int:
    dd1, dd2 = d1.day, d2.day
    if eurobond:
        dd1, dd2 = min(dd1, 30), min(dd2, 30)
    else:
        if dd1 == 31:
            dd1 = 30
        if dd2 == 31 and dd1 == 30:
            dd2 = 30
    return 360 * (d2.year - d1.year) + 30 * (d2.month - d1.month) + (dd2 - dd1)


def _diy(y: int) -> int:
    return 366 if calendar.isleap(y) else 365


def _yf_act_act_isda(d1: date, d2: date) -> float:
    if d1 == d2:
        return 0.0
    if d1 > d2:
        return -_yf_act_act_isda(d2, d1)
    if d1.year == d2.year:
        return (d2 - d1).days / _diy(d1.year)
    first = (date(d1.year + 1, 1, 1) - d1).days / _diy(d1.year)
    last = (d2 - date(d2.year, 1, 1)).days / _diy(d2.year)
    return first + (d2.year - d1.year - 1) + last
