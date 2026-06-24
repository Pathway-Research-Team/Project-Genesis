# KILLED — Reversal After Failed Breakdown / Breakout (prior-day levels, the "spring"/stop-run)

**Date:** 2026-06-17 · **Verdict:** KILL (gate 1 — expectancy ≤ 0 net cost, all 8 cells)
**Archetype #15.** Script: `ml/experiments/failed_breakout_reversal_20260617.py`

## 1–2. Name & plain-English thesis
**Failed-breakdown/breakout reversal.** When price pokes **below the prior day's low** and then **reclaims it** (closes back above), the breakdown trapped sellers who must cover → reversal up (long). Mirror: poke **above prior-day high**, close back below → trapped longs → reversal down (short). A mean-reversion / stop-run archetype distinct from the (dead) continuation breakouts. The regime test (high-vol breakouts mean-revert) gave it a real prior.

## 3–4. Timeframe / tickers
5-minute and 15-minute RTH; SPY/QQQ/IWM; 2019-06 → 2026-06 (1,423–1,787 trades/cell).

## 5–9. Rules
- **Level:** prior-day RTH high (PDH) / low (PDL). **Trigger:** poke beyond the level, then a bar **closes back inside** (reclaim/reject) without re-breaking that bar's extreme. **Entry:** next-bar open. One/day/direction, cutoff 15:30.
- **Exit:** same-day close (CLOSE = mission's intraday) AND next session open (O/NIGHT cross-check). No bracket. **Cost** 5bp.

## 10–16. Results — net 5bp (all KILL)

| Cell | n | Win | avgW | avgL | PF | exp/t | drift | nullP | maxDD | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| FailBkdn-LONG-5m-CLOSE | 1624 | 47% | +0.62% | −0.64% | 0.86 | −0.048% | −0.043% | 0.615 | −60% | exp ≤ 0 |
| FailBkdn-LONG-15m-CLOSE | 1423 | 47% | +0.56% | −0.60% | 0.83 | −0.054% | −0.043% | 0.713 | −62% | exp ≤ 0 |
| FailBkout-SHORT-5m-CLOSE | 1787 | 42% | +0.67% | −0.56% | 0.86 | −0.046% | +0.043% | **1.000** | −62% | exp ≤ 0 |
| FailBkout-SHORT-15m-CLOSE | 1514 | 43% | +0.61% | −0.51% | 0.90 | −0.030% | +0.043% | **1.000** | −44% | exp ≤ 0 |
| FailBkdn-LONG-5m-O/NIGHT | 1624 | 52% | +0.84% | −0.91% | 1.01 | +0.005% | −0.043% | 0.005 | −43% | fails drift/B&H |
| FailBkdn-LONG-15m-O/NIGHT | 1423 | 51% | +0.82% | −0.86% | 1.01 | +0.002% | −0.043% | 0.011 | −43% | fails drift/B&H |
| FailBkout-SHORT-5m-O/NIGHT | 1787 | 42% | +0.88% | −0.80% | 0.79 | −0.100% | +0.043% | 1.000 | −86% | exp ≤ 0 |
| FailBkout-SHORT-15m-O/NIGHT | 1514 | 43% | +0.82% | −0.78% | 0.80 | −0.091% | +0.043% | 1.000 | −78% | exp ≤ 0 |

## Gauntlet
- **Intraday (CLOSE):** all negative, win 42–47%. Long nullP 0.61–0.71 (no timing edge); **short nullP 1.000** (worse than random — fights drift). KILL gate 1.
- **Overnight (O/NIGHT):** the long version reaches only ~breakeven (+0.002–0.005%) and **fails the drift/B&H gate** (ci_lo < 0) — it inherits a sliver of overnight drift but, unlike the late-day-momentum carry, does **not** beat the overnight benchmark. Short overnight strongly negative (fights upward drift). No survivor either way.

## 27–28. Verdict / grade
**KILL — all 8 cells.** Grade: Kill.

---

## Lesson learned
The stop-run reversal is no exception: failing a prior-day level and reclaiming it carries no intraday dollar edge (long) and is anti-predictive short. Mean-reversion *structure* (level reclaim) is no better than mean-reversion *deviation* (oversold snapback) or *continuation* (breakouts) — all are coin flips net of cost. With archetype #15 covered, **every classic intraday setup on the required list has now been tested directly or via a tested equivalent, and all die.** Confirms the standing **NO TRADE intraday** verdict. See the final report in `reports/`.
