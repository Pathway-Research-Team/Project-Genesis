# Inside-Bar & NR7 Continuation — Volatility Contraction → Expansion (15m & 5m)

**Date:** 2026-06-17  **Verdict:** KILL (gate 1 — expectancy ≤ 0 net of cost, all 8 cells)
**Test-queue item #3.** Script: `ml/experiments/inside_bar_20260617.py`

## Plain-English thesis
When a bar gets unusually quiet — an **inside bar** (its whole range sits inside the prior bar) or an
**NR7** (narrowest range of the last 7 bars) — the market is "coiling," and the next move should be a
**volatility expansion**. The classic play: trade the breakout of that quiet bar's range in the breakout's
direction (continuation). Tested inside-bar and NR7, plain and with a VWAP trend filter, on 15m and 5m.

## Setup
- **Markets:** SPY, QQQ, IWM   **Timeframes:** 15-minute (primary, per queue) and 5-minute RTH bars, real Polygon minute data 2019-06 → 2026-06
- **Entry:** first contraction bar of the day in the 10:00–15:00 ET window; wait for a 5m/15m **close** beyond its high (long) or low (short); enter the **next bar open** (no intrabar fill assumption).
- **Trend-filter variant (TF):** long only if the contraction bar closed above session VWAP; short only if below.
- **Exit:** same-day RTH close. **Stop/Target:** none — honest hold-to-EOD dollars. **Time-exit:** EOD.
- **Cost:** 5 bp round-trip; 10 bp stress.

## Results (pooled SPY+QQQ+IWM, net 5 bp)
| Cell | n | %long | win | avgW | avgL | PF | exp/t | nullP | SPYexp | expand% | verdict |
|------|---|-------|-----|------|------|----|-------|-------|--------|---------|---------|
| IB-cont raw 15m | 4681 | 54% | 45% | +0.43 | −0.43 | 0.80 | **−0.048%** | 1.000 | −0.047% | 77% | KILL |
| IB-cont TF 15m  | 2410 | 60% | 47% | +0.39 | −0.41 | 0.84 | **−0.035%** | 0.967 | −0.039% | 76% | KILL |
| NR-cont raw 15m | 5280 | 54% | 45% | +0.48 | −0.47 | 0.85 | **−0.037%** | 1.000 | −0.047% | 80% | KILL |
| NR-cont TF 15m  | 2800 | 60% | 48% | +0.46 | −0.46 | 0.89 | **−0.026%** | 0.877 | −0.032% | 78% | KILL |
| IB-cont raw 5m  | 5298 | 51% | 47% | +0.60 | −0.62 | 0.87 | **−0.044%** | 1.000 | −0.026% | 78% | KILL |
| IB-cont TF 5m   | 2781 | 55% | 50% | +0.55 | −0.62 | 0.87 | **−0.040%** | 0.993 | −0.013% | 76% | KILL |
| NR-cont raw 5m  | 5298 | 53% | 48% | +0.62 | −0.63 | 0.89 | **−0.036%** | 1.000 | −0.032% | 86% | KILL |
| NR-cont TF 5m   | 2807 | 57% | 50% | +0.57 | −0.63 | 0.91 | **−0.028%** | 0.924 | −0.018% | 84% | KILL |

- **Trades:** 2,410–5,298/cell (well powered). **Win:** 45–50% (nowhere near 75–85%). **PF:** 0.80–0.91. **Expectancy:** negative in every cell.

## Validation battery
- **Net-of-cost expectancy:** FAILS — negative for all 8 cells. (Gate 1 → KILL.)
- **Mechanism check (the interesting part):** the contraction→expansion premise is **REAL** — 76–86% of breakout bars had a larger range than the contraction bar. But expansion is **symmetric**: it happens in both directions, so the breakout *direction* is still a ~50% coin flip (win 45–50%, avgW≈avgL). A true mechanism that carries no directional edge.
- **Random-entry null:** raw variants p≈1.000 (no better than random). TF variants improve to p 0.88–0.99 — the trend filter is a *faint, non-significant* tilt that cuts trade count ~half and trims the loss, but never reaches significance and never turns positive.
- **Per-ticker:** all negative, including SPY alone. **Year-by-year:** mostly negative; isolated small positive years (2020 NR; 2024–25 5m) with no concentration — no year carries it.
- **10 bp stress:** moot — negative at 5 bp.

## Why it failed
Identical disease to the opening-range break and VWAP cross: ~50% win, avgW≈avgL, near-zero gross,
and the 5 bp spread bleeds it across thousands of trades. The volatility-contraction signal correctly
predicts *that* a bigger move is coming, but not *which way* — and on liquid index ETFs the directional
component is noise. The trend filter (the one lever that helped) only narrows the loss; it cannot create
a positive edge.

## Lesson learned
**Volatility contraction → expansion is a real, confirmable phenomenon (76–86% expand), but it is
direction-agnostic and therefore not tradeable as a directional breakout on SPY/QQQ/IWM.** This is the
third deterministic-price-action archetype in a row to die the same way — the recurring truth is that
intraday *direction* on index ETFs is ~random, and the only persistent thing (drift) is smaller than the
spread. A useful corollary: if a future strategy wants to exploit contraction, it must monetize the
*volatility* itself (e.g. a non-directional/options structure), not bet on the breakout direction.
**Final verdict: KILL.**
