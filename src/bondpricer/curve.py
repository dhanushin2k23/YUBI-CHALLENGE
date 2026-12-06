"""Market data: zero curve (continuous compounding), linear interpolation on zero rates, flat extrapolation."""
from __future__ import annotations
import math
from bisect import bisect_left
from dataclasses import dataclass


@dataclass(frozen=True)
class ZeroCurve:
    tenors: tuple   # years, strictly increasing, > 0
    rates: tuple    # continuously-compounded zero rates

    def __post_init__(self):
        if len(self.tenors) != len(self.rates) or not self.tenors:
            raise ValueError("tenors/rates must be same non-zero length")
        if any(t <= 0 for t in self.tenors) or any(b <= a for a, b in zip(self.tenors, self.tenors[1:])):
            raise ValueError("tenors must be positive and strictly increasing")

    def rate(self, t: float) -> float:
        ts, rs = self.tenors, self.rates
        if t <= ts[0]:
            return rs[0]
        if t >= ts[-1]:
            return rs[-1]
        i = bisect_left(ts, t)
        w = (t - ts[i - 1]) / (ts[i] - ts[i - 1])
        return rs[i - 1] + w * (rs[i] - rs[i - 1])

    def df(self, t: float, spread: float = 0.0) -> float:
        if t < 0:
            raise ValueError("negative time")
        return math.exp(-(self.rate(t) + spread) * t)
