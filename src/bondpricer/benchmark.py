"""Synthetic, seeded workload (not hardcoded bonds). Reports latency percentiles, throughput, round-trip error."""
from __future__ import annotations
import platform
import random
import statistics
import time
from datetime import date, timedelta

from .daycount import DayCount
from .pricing import Bond, price_from_yield, yield_from_clean_price


def make_bonds(n: int, seed: int = 7):
    rnd = random.Random(seed)
    out = []
    dcs = list(DayCount)
    for _ in range(n):
        issue = date(2015, 1, 1) + timedelta(days=rnd.randint(0, 3650))
        mat = issue + timedelta(days=365 * rnd.randint(2, 30) + rnd.randint(0, 364))
        b = Bond(issue, mat, round(rnd.uniform(0.0, 0.12), 4), rnd.choice([1, 2, 4, 12]), rnd.choice(dcs))
        settle = issue + timedelta(days=rnd.randint(0, max(1, (mat - issue).days - 2)))
        out.append((b, settle, rnd.uniform(0.01, 0.15)))
    return out


def main(n: int = 20000):
    data = make_bonds(n)
    lat, t0 = [], time.perf_counter()
    for b, s, y in data:
        a = time.perf_counter_ns()
        price_from_yield(b, s, y)
        lat.append(time.perf_counter_ns() - a)
    total = time.perf_counter() - t0
    lat.sort()
    solve_lat, max_err = [], 0.0
    for b, s, y in data[:5000]:
        clean = price_from_yield(b, s, y).clean
        a = time.perf_counter_ns()
        y2 = yield_from_clean_price(b, s, clean)
        solve_lat.append(time.perf_counter_ns() - a)
        max_err = max(max_err, abs(y2 - y))
    solve_lat.sort()
    pct = lambda xs, p: xs[min(len(xs) - 1, int(p * len(xs)))] / 1000
    print(f"env: python {platform.python_version()} {platform.machine()} | bonds={n} seed=7 (mixed freq/daycount)")
    print(f"price_from_yield: p50={pct(lat,.5):.1f}us p99={pct(lat,.99):.1f}us throughput={n/total:,.0f}/s (1 core)")
    print(f"yield solve:      p50={pct(solve_lat,.5):.1f}us p99={pct(solve_lat,.99):.1f}us")
    print(f"round-trip max |y_solved - y| = {max_err:.2e}")


if __name__ == "__main__":
    main()
