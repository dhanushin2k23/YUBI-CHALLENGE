# Problem 1 – High-Precision Bond Pricing Engine
**Candidate Name:** S Dhanush <FULL NAME>
**Institution & Roll Identifier:** VIT Bhopal University |  23BCE11429<ROLL NUMBER>
**GitHub Repository Link:** https://github.com/dhanushin2k23/YUBI-CHALLENGE.git<URL>
**Target Commit Hash:** 10d73f5616b6eb781f7a504d36fdcd51345a4d71<SHA>

## 1. Problem Definition
Price fixed-coupon bonds deterministically from market inputs (yield or zero curve) under term-sheet conventions: day-count, coupon schedule, accrued interest, clean/dirty price, yield inversion, risk, and a demand-elasticity estimate.

## 2. Solution Approach with use case
1. User supplies bond terms (issue, maturity, coupon, frequency, day-count) + settlement + either a yield or a clean price (CLI reads JSON).
2. Engine builds the schedule, locates the coupon period containing settlement, computes accrued.
3. Outputs clean/dirty/accrued, YTM, modified duration, convexity, DV01.
4. Curve mode prices off a zero curve (+ optional z-spread).

Trade-offs: float64 over Decimal (≈10× faster; error ~1e-13 on price, far below quote tick); pure stdlib (zero dependency risk, slower than NumPy vectorisation); weekend/holiday adjustment omitted because ICMA accrual uses unadjusted dates.

## 3. User Interface
CLI table (`python -m bondpricer.cli file.json`). No GUI: out of scope for a pricing kernel.

## 4. System Architecture & Technical Approach
Street convention per 100 face: with settlement in period [P,N), a = DC(P,S)/DC(P,N), w = 1−a, n coupons left:
dirty(y) = Σ CF_k (1+y/f)^−(w+k); clean = dirty − a·c/f·100.
- Schedules are generated backward from maturity as `maturity − k·step` months (anchored, so month-end clamping never drifts) with an EOM rule; cached with `lru_cache`.
- Yield solver: price is strictly decreasing in y, so the root is unique; safeguarded Newton (analytic derivative) inside a maintained bisection bracket — guaranteed convergence, ~5 iterations typical.
- Duration/convexity analytic; verified against finite differences.
- Curve: continuous zero rates, linear interpolation, flat extrapolation.
- Elasticity: log-log OLS for constant-elasticity demand Q = A·P^e; returns e, A, R².
Day-counts: 30/360 (bond basis), 30E/360, ACT/360, ACT/365F, ACT/ACT.

## 5. Invariants, Concurrency & Edge Conditions
Invariants (tested): par bond prices at 100 on a coupon date for every day-count × frequency; price strictly decreasing in yield; yield→price→yield round trip < 1e-9 over 1,500 random bonds; accrued ∈ [0, coupon); dirty − accrued = clean; bitwise determinism; analytic duration/convexity = finite difference; zero-coupon closed form exact.
Concurrency: pure functions, frozen dataclasses, no shared mutable state except an `lru_cache` (thread-safe in CPython) — safe to parallelise by process.
Edge cases: EOM/leap-day schedules, settlement on coupon date, one day before maturity, negative and extreme yields, invalid frequency/dates/coupon/price rejected with ValueError, non-monotone curve tenors.

## 6. Empirical Benchmarks
Environment: Python 3.12.3, x86_64 sandbox, 1 core, 20,000 seeded synthetic bonds (random freq 1/2/4/12, all day-counts, 2–30y). **[RE-RUN ON YOUR MACHINE AND REPLACE]**
- price_from_yield: p50 39 µs, p99 308 µs, ~14k prices/s/core
- yield solve: p50 20 µs, p99 336 µs
- round-trip max |Δy| = 3.9e-14
Baseline assumption: no external market data; inputs are synthetic.

## 7. Trade-Off Analysis & Scalability Limits
Limits: no holiday calendars, stub periods, ex-coupon, callable/floating bonds. Elasticity assumes constant-elasticity demand (misspecified if demand is kinked).
At 10× scale: the Python per-cash-flow loop is the bottleneck (cost ∝ coupons remaining; monthly 30y bonds are the p99). Remedy: closed-form geometric-series PV, NumPy/Rust vectorised kernel batching by (freq, n), process-pool sharding, schedule cache keyed by terms.

## 8. AI Assistance Audit Log
Tools: Claude (code generation). **[WRITE YOUR OWN REAL ENTRY: one concrete bug/flaw you found in AI output and how you diagnosed and fixed it. Do not copy a fabricated one.]**
