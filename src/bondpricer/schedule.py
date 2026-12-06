"""Coupon schedule generation: backward from maturity, anchored (no drift), with end-of-month rule."""
from __future__ import annotations
import calendar
from datetime import date
from functools import lru_cache


def _is_eom(d: date) -> bool:
    return d.day == calendar.monthrange(d.year, d.month)[1]


def add_months(d: date, months: int, eom: bool) -> date:
    y, m0 = divmod(d.year * 12 + (d.month - 1) + months, 12)
    m = m0 + 1
    last = calendar.monthrange(y, m)[1]
    return date(y, m, last if eom else min(d.day, last))


@lru_cache(maxsize=8192)
def coupon_dates(maturity: date, issue: date, freq: int, eom_rule: bool = True) -> tuple:
    """Ascending unadjusted coupon dates. dates[0] is the nominal period start (<= issue),
    dates[-1] == maturity. Each date is computed from the maturity anchor (k*step months),
    never iteratively, so month-end clamping cannot drift."""
    if freq not in (1, 2, 3, 4, 6, 12):
        raise ValueError("freq must divide 12")
    if issue >= maturity:
        raise ValueError("issue must be before maturity")
    step = 12 // freq
    eom = eom_rule and _is_eom(maturity)
    out = [maturity]
    k = 1
    while True:
        d = add_months(maturity, -k * step, eom)
        out.append(d)
        if d <= issue:
            break
        k += 1
    out.reverse()
    return tuple(out)
