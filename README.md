# Yubi Challenge – Problem 1: High-Precision Bond Pricing Engine

A deterministic, dependency-free (stdlib only) bond pricing kernel: coupon schedules, five day-count conventions, accrued interest, clean/dirty pricing from yield or a zero curve, a guaranteed-convergence yield solver, risk measures, and a price-elasticity estimator. Every claim below is backed by an automated test.

## Run it (one command)

```bash
make run
```

Builds the pinned Docker image, runs the 41-test suite, prices the sample bonds, and runs a seeded benchmark. No Docker? `make local` does the same with a local Python 3.12.

## Sample output

```
id                  clean     dirty  accrued    ytm%  modDur   convex    DV01
IN-7.5-2031      101.2500  102.9792   1.7292  7.1506   3.549    15.58  0.0365
US-4.25-2034      98.1640   99.3263   1.1623  4.5500   6.077    43.72  0.0604
CORP-9.1-2028     98.4000  100.1062   1.7063 10.2171   1.413     2.45  0.0141
ZERO-2030         80.7768   80.7768   0.0000  7.0000   2.998    10.44  0.0242
ANNUAL-8-2029     99.0130  105.8294   6.8164  8.5000   1.779     5.07  0.0188
```

Input is JSON (`data/sample_bonds.json`); each bond gives terms, a settlement date, and either `yield` or `clean_price`.

## Architecture

```
 JSON / API call
       │
       ▼
  Bond(issue, maturity, coupon, freq, daycount)      ← validated, frozen (immutable)
       │
       ├─► schedule.py   coupon dates, anchored to maturity, EOM rule, cached
       ├─► daycount.py   30/360 · 30E/360 · ACT/360 · ACT/365F · ACT/ACT
       │
       ▼
  pricing.py ──► price_from_yield ─► Quote(clean, dirty, accrued)
       │     ├─► yield_from_clean_price   (safeguarded Newton + bisection bracket)
       │     ├─► risk_measures            (Macaulay, modified, convexity, DV01)
       │     └─► price_from_curve ◄── curve.py (ZeroCurve, z-spread)
       │
  demand.py       price elasticity of demand (log-log OLS)
  benchmark.py    seeded synthetic workload → latency / throughput / round-trip error
```

## The math

Per 100 face value, settlement `S` inside coupon period `[P, N)`, `f` payments/year, `n` coupons remaining:

```
a        = DC(P, S) / DC(P, N)              accrual fraction
w        = 1 − a
dirty(y) = Σ_{k=0}^{n−1} CF_k · (1 + y/f)^−(w+k)
accrued  = a · (coupon/f) · 100
clean    = dirty − accrued
```

- **Yield solver:** price is strictly decreasing in `y`, so the root is unique. Newton with the analytic derivative runs inside a maintained bisection bracket, so it always converges (typically about 5 iterations).
- **Risk:** analytic first and second derivatives, cross-checked against finite differences in the tests. DV01 = modified duration × dirty price × 1bp.
- **Curve pricing:** continuously compounded zero rates, linear interpolation, flat extrapolation, optional parallel z-spread.
- **Elasticity:** constant-elasticity demand `Q = A·P^e`, fitted by OLS on log–log data; returns `e`, `A`, `R²`.

## Design decisions

| Decision | Why | Cost |
|---|---|---|
| float64 instead of Decimal | much faster; error ~1e-13 on price, far below a quote tick | not bit-exact decimal arithmetic |
| Schedule dates = `maturity − k·step` months | month-end clamping can never accumulate drift | recomputed per bond (cached by terms) |
| Safeguarded Newton | quadratic convergence plus a guaranteed bracket | slightly more code than plain bisection |
| stdlib only | zero dependency risk in a pinned build | no NumPy vectorisation |
| Frozen dataclasses, pure functions | thread-safe and deterministic | none material |

## Invariants verified by tests (`tests/test_bondpricer.py`)

| Invariant | Test |
|---|---|
| Par bond (coupon = yield, on a coupon date) prices at exactly 100, for every day-count × frequency | `test_par_bond_on_coupon_date` |
| Price strictly decreasing in yield | `test_price_monotone_decreasing_in_yield` |
| yield → price → yield round trip < 1e-9 over 1,500 random bonds | `test_yield_roundtrip_randomised` |
| Zero-coupon matches closed form `100/(1+y/f)^n` | `test_zero_coupon_closed_form` |
| `dirty − accrued = clean`; accrued within `[0, coupon)` | `test_known_value_midperiod`, `test_accrued_monotone_and_bounded_within_period` |
| Duration and convexity match finite differences | `test_duration_matches_finite_difference` |
| Bitwise determinism | `test_determinism_bitwise` |
| Flat curve equals direct continuous discounting | `test_flat_curve_matches_continuous_discounting` |
| Elasticity recovered exactly from synthetic data | `test_elasticity_recovers_truth` |

**Edge cases covered:** month-end and leap-day schedules, settlement on a coupon date, one day before maturity, negative and extreme yields, invalid frequency, dates, coupon or price (rejected with `ValueError`), non-monotone curve tenors.

## Benchmarks

`python -m bondpricer.benchmark`: 20,000 seeded synthetic bonds, random frequency (1/2/4/12), all day-counts, 2–30 year tenors.

Reference run (Python 3.12, x86_64, 1 core): price p50 ≈ 39 µs, p99 ≈ 308 µs, ≈ 14k prices/s; yield solve p50 ≈ 20 µs; round-trip max |Δy| ≈ 4e-14. Numbers are machine-dependent; run it yourself. The p99 is driven by monthly-pay 30-year bonds (cost ∝ coupons remaining).

## Repository layout

```
├── README.md
├── SUBMISSION.md          write-up (≤ 800 words)
├── Dockerfile             python:3.12.8-slim, pinned deps
├── Makefile               make run | make local
├── requirements.txt       fully pinned
├── data/sample_bonds.json
├── src/bondpricer/        daycount · schedule · pricing · curve · demand · cli · benchmark
└── tests/test_bondpricer.py   41 tests: unit, edge-case, invariant
```

## Known limitations

- No holiday calendars or business-day adjustment of payment dates (accrual uses unadjusted dates, as in ICMA).
- No short or long first-coupon (stub) handling; the first period is treated as regular.
- No ex-coupon periods, callable, floating-rate, or amortising bonds.
- Pure-Python loop per cash flow; the 10× scaling plan (closed-form geometric PV, vectorised/Rust kernel, process sharding) is in `SUBMISSION.md` §7.
- Elasticity assumes constant-elasticity demand.