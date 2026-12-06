from __future__ import annotations
import json
import sys
from datetime import date

from .daycount import DayCount
from .pricing import Bond, price_from_yield, risk_measures, yield_from_clean_price


def run(path: str) -> list:
    rows = []
    for r in json.load(open(path)):
        bond = Bond(date.fromisoformat(r["issue"]), date.fromisoformat(r["maturity"]), r["coupon"],
                    r["freq"], DayCount(r["daycount"]))
        settle = date.fromisoformat(r["settle"])
        if "yield" in r:
            y = r["yield"]
        else:
            y = yield_from_clean_price(bond, settle, r["clean_price"])
        q = price_from_yield(bond, settle, y)
        k = risk_measures(bond, settle, y)
        rows.append((r["id"], q.clean, q.dirty, q.accrued, y, k.modified, k.convexity, k.dv01))
    return rows


def main(argv=None):
    path = (argv or sys.argv[1:] or ["data/sample_bonds.json"])[0]
    print(f"{'id':<15}{'clean':>10}{'dirty':>10}{'accrued':>9}{'ytm%':>8}{'modDur':>8}{'convex':>9}{'DV01':>8}")
    for i, c, d, a, y, m, cv, dv in run(path):
        print(f"{i:<15}{c:>10.4f}{d:>10.4f}{a:>9.4f}{y*100:>8.4f}{m:>8.3f}{cv:>9.2f}{dv:>8.4f}")


if __name__ == "__main__":
    main()
