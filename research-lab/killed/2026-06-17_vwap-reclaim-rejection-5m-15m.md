# VWAP Reclaim Continuation & VWAP Rejection / Bounce (5m & 15m)

**Date:** 2026-06-17  **Verdict:** KILL (gate 1 — expectancy ≤ 0 net of cost, all 8 cells)
**Test-queue item #2.** Script: `ml/experiments/vwap_20260617.py`

## Plain-English thesis
VWAP (volume-weighted average price, reset each morning) is the day's "fair value" line that big
institutions benchmark against. The folklore: (A) when price crosses back above VWAP it keeps running —
*reclaim continuation* (and the mirror, losing VWAP → keeps falling); (B) in an uptrend a dip **to** VWAP
that holds is a buy — *support bounce* — and in a downtrend a poke **into** VWAP that fails is a short —
*rejection*. Tested all four, dollar-first, exit at the 4pm close.

## Setup
- **Markets:** SPY, QQQ, IWM   **Timeframes:** 5-minute and 15-minute RTH bars, real Polygon minute data 2019-06 → 2026-06
- **Session VWAP:** `cumsum(typical·volume)/cumsum(volume)`, typical=(H+L+C)/3, reset each RTH day.
- **Entries** (first qualifying signal per day per direction; window 09:45–15:30 ET; enter next-bar open):
  - reclaim-long: prev close < VWAP and curr close > VWAP
  - loss-short: prev close > VWAP and curr close < VWAP
  - support-long: uptrend (close>VWAP), bar low dips ≤VWAP but close>VWAP
  - reject-short: downtrend (close<VWAP), bar high pokes ≥VWAP but close<VWAP
- **Exit:** same-day RTH close (no overnight). **Stop/Target:** none — honest hold-to-EOD dollars (a bracket would only re-create the documented win-rate illusion). **Time-exit:** EOD.
- **Cost:** 5 bp round-trip (≈1bp spread/side + slippage on these ETFs). Stress at 10 bp.

## Results (pooled SPY+QQQ+IWM, net 5 bp)
| Cell | n | %long | win | avgW | avgL | PF | exp/t | nullP | SPYexp | verdict |
|------|---|-------|-----|------|------|----|-------|-------|--------|---------|
| reclaim-long 5m | 4763 | 100% | 50% | +0.60 | −0.68 | 0.90 | **−0.034%** | 0.179 | −0.029% | KILL |
| loss-short 5m | 4711 | 0% | 43% | +0.69 | −0.63 | 0.84 | **−0.059%** | 1.000 | −0.066% | KILL |
| support-long 5m | 4460 | 100% | 50% | +0.58 | −0.67 | 0.89 | **−0.037%** | 0.294 | −0.047% | KILL |
| reject-short 5m | 4245 | 0% | 43% | +0.67 | −0.64 | 0.81 | **−0.068%** | 1.000 | −0.073% | KILL |
| reclaim-long 15m | 4438 | 100% | 50% | +0.55 | −0.64 | 0.87 | **−0.041%** | 0.400 | −0.033% | KILL |
| loss-short 15m | 4361 | 0% | 43% | +0.66 | −0.60 | 0.84 | **−0.055%** | 1.000 | −0.064% | KILL |
| support-long 15m | 4195 | 100% | 51% | +0.55 | −0.65 | 0.89 | **−0.034%** | 0.184 | −0.045% | KILL |
| reject-short 15m | 3831 | 0% | 44% | +0.65 | −0.63 | 0.80 | **−0.070%** | 1.000 | −0.078% | KILL |

- **Trades:** 3,831–4,763/cell (well powered). **Win rate:** 43–51% (nowhere near 75–85%). **PF:** 0.80–0.90 (<1 = losing). **Expectancy:** negative in every cell.

## Validation battery
- **Net-of-cost expectancy:** FAILS — negative for all 8 cells. (Gate 1 → KILL.)
- **Per-ticker:** all negative, including SPY alone (reclaim-long SPY −0.029% to −0.033%; shorts −0.06% to −0.09%).
- **Year-by-year:** negative essentially every year; no single good year to remove. (reclaim-long shows tiny +0.02%/+0.03% only in 2026.)
- **Random-entry null:** the **short** setups are *worse than random* (p=1.00) — shorting liquid index ETFs intraday fights the structural upward drift. The **long** setups very faintly beat a random long entry (exp −0.034% vs same-window long-drift −0.044%, null p 0.18–0.40) — a non-significant timing tilt that still **loses money** after cost.
- **10 bp cost stress:** moot — already negative at 5 bp.
- **Benchmark-column caveat (honesty):** the *short* cells' displayed "drift" baseline carries a +2×cost sign artifact (a cost-inclusive long-drift was negated). This is NOT used for any verdict — every cell fails gate 1 (negative expectancy) before the benchmark gate is reached — but it is flagged rather than published as a clean number. Long-cell drift figures are correct.

## Why it failed
Same disease as the opening-range break: ~50% win, avgW≈avgL, hold-to-EOD gross ≈ 0, and the 5 bp
spread turns a coin flip into a steady bleed across ~4k trades/cell. VWAP timing adds, at most, a faint
*non-significant* improvement over a random long entry — not nearly enough to clear cost. Shorting is
strictly worse (it fights the drift). No timeframe (5m vs 15m), direction, or continuation-vs-bounce
variant escapes gate 1.

## Lesson learned
On SPY/QQQ/IWM, VWAP reclaim/loss and VWAP bounce/reject have **no tradeable hold-to-EOD dollar edge** —
the long versions are marginally-better-than-random *timing* but still negative after cost; the short
versions lose to drift. Reinforces the standing rule: judge intraday by dollars vs same-window drift,
never by a bracketed win rate. **Final verdict: KILL.**
