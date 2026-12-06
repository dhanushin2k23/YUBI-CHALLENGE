"""Price elasticity of demand (log-log OLS, constant-elasticity model Q = A * P^e)."""
from __future__ import annotations
import math


def estimate_elasticity(prices, quantities):
    """Returns (elasticity e, A, r2). Requires >=2 points, all positive, non-constant prices."""
    if len(prices) != len(quantities) or len(prices) < 2:
        raise ValueError("need >=2 paired observations")
    if any(p <= 0 for p in prices) or any(q <= 0 for q in quantities):
        raise ValueError("prices and quantities must be positive")
    x = [math.log(p) for p in prices]
    y = [math.log(q) for q in quantities]
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    if sxx == 0:
        raise ValueError("prices have zero variance")
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    e = sxy / sxx
    b0 = my - e * mx
    ss_tot = sum((b - my) ** 2 for b in y)
    ss_res = sum((b - (b0 + e * a)) ** 2 for a, b in zip(x, y))
    r2 = 1.0 if ss_tot == 0 else 1.0 - ss_res / ss_tot
    return e, math.exp(b0), r2


def classify(e: float) -> str:
    return "elastic" if abs(e) > 1 else "unit-elastic" if abs(e) == 1 else "inelastic"


def quantity_at(price: float, e: float, a: float) -> float:
    return a * price ** e
