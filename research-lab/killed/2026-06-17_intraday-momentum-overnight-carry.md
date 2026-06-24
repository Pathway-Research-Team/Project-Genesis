# KILLED (demoted from Watchlist) — Intraday-Momentum → Overnight Carry selection edge

**Date:** 2026-06-17 · **Verdict:** KILL (selection-edge claim fails out-of-sample + proper multiple-testing)
**Prosecution of the former watchlist B− lead.** Scripts: `lateday_continuation_20260617.py` (discovery) + `prosecute_overnight_carry_20260617.py` (this kill).

## The claim being prosecuted
"If SPY/QQQ/IWM is **up by 2pm**, buy at 2pm and hold overnight — this beats holding overnight
*unconditionally* (adds alpha over plain overnight beta)." Discovery showed +0.068%/t net 5bp, selection
edge +0.060% with a day-block CI excluding 0. It was flagged WATCHLIST with four pre-registered tests
required before promotion. Those tests were run; it fails the two that matter.

## Test 1 — Multiple-testing deflation (best of an 8-cell family: 4 decision times × {LS, L})
| cell | n | cond %/t | uncond %/t | **edge %/t** | edge CI95 | 1-sided p |
|------|---|----------|------------|--------------|-----------|-----------|
| 14:00-L | 2744 | +0.068 | +0.008 | **+0.060** | [+0.021, +0.100] | 0.001 |
| 14:30-L | 2776 | +0.047 | +0.001 | +0.046 | [+0.009, +0.085] | 0.006 |
| 15:00-L | 2760 | +0.048 | −0.005 | +0.053 | [+0.015, +0.089] | 0.004 |
| 15:30-L | 2790 | +0.026 | −0.000 | +0.026 | [−0.010, +0.062] | 0.068 |
| all LS cells | ~5244 | ≈ uncond | — | ≈ 0 | straddles 0 | 0.33–0.75 |

- The long-only cells show a **consistent** positive pattern (good — not a single lucky cell); shorts add nothing.
- **Bonferroni** on the best cell: 0.001 × 8 = **0.008** (would pass).
- **White's Reality Check** (max-stat bootstrap, correlation-aware — the correct test for "best of a family"): **p = 0.132 → FAILS at 5%.** When the proper FWER test that accounts for searching 8 correlated cells disagrees with Bonferroni, the Reality Check governs. The best edge is **not** robustly significant after deflation.

## Test 2 — True out-of-sample split (THE decisive test)
- Select the best cell on **2019–2022**: winner = 14:00-L, **in-sample edge +0.108%/t** (strong).
- Validate that SAME cell, untouched, on **2023–2026**: **edge +0.009%/t, CI95 [−0.036, +0.056], p = 0.340.**
- The conditional (+0.013%) barely exceeds unconditional (+0.003%); **the edge vanishes out-of-sample.** The
  in-sample +0.108% was a 2019–2022 (vol-rich: COVID 2020, 2021–22 trend) artifact that does not replicate.

## Test 3 — Ex-2020
Full-period ex-2020 edge +0.043%/t, CI [+0.005, +0.080], p=0.013 — *positive*, but carried by 2019/2021/2022.
Combined with Test 2, this confirms the edge is **regime-specific to the early sample**, not persistent.

## Test 4 — MOO auction slippage
Selection edge is slippage-invariant (cancels in cond−uncond). But the *tradeable raw* conditional return
decays +0.068% → +0.048% (+2bp) → +0.018% (+5bp extra). Thin, and negative on the dead 2023–2026 half.

## Verdict & lesson
**KILL the selection-edge claim.** It fails out-of-sample (the whole 2023–2026 half is flat) and fails the
correlation-aware multiple-testing correction (White's RC p=0.132). The discovery edge was an in-sample,
early-regime artifact amplified by best-of-family selection. What remains is just the **plain unconditional
overnight beta**, which is already documented honestly as `watchlist/2026-06-17_overnight-effect-decomposition.md`
(WATCHLIST: real but 55% win, off-mission, cost-fragile).

**Lesson:** an apparent "alpha over the benchmark" that rests on the best of a correlated family MUST clear
(a) a correlation-aware FWER test (not just Bonferroni) and (b) a genuine out-of-sample split. This one cleared
neither. The afternoon-momentum signal does **not** add tradeable value over simply holding overnight.
**Final verdict: KILL (selection edge); parent overnight beta stays on WATCHLIST.**
