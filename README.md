# Yubi Challenge – Problem 1: High-Precision Bond Pricing Engine

**Run (builds + tests + demo + benchmark, ~30s):**
```
make run          # docker build && docker run
```
No Docker: `make local`

## Flow
`data/sample_bonds.json` -> `cli.py` -> `schedule.py` (coupon dates) -> `daycount.py` (accrual) -> `pricing.py` (price / yield / risk) ; `curve.py` (zero-curve pricing) ; `demand.py` (price elasticity) ; `benchmark.py` (seeded synthetic workload).

## Layout
`src/bondpricer/` code | `tests/` 41 tests (unit, edge, invariants) | `SUBMISSION.md` write-up | pinned `requirements.txt`, `Dockerfile` (python:3.12.8-slim)

## Known limits
No holiday calendars/business-day adjustment, no stub (short/long first coupon) handling, no ex-coupon periods, float64 (not Decimal). See SUBMISSION.md §7.
