# ICT / Smart-Money-Concepts: Fair Value Gaps + Order Blocks + Market Bias (and their confluence)

**Date:** 2026-06-18 · **Verdict:** KILL (every variant negative net cost; win <50%; no better than random; confluence adds nothing)
User request: test FVG, order blocks, market bias, AND "the relationship between the three." Script: `ml/experiments/fvg_smc_20260618.py`

## Plain-English thesis (the ICT/SMC playbook)
- **Fair Value Gap (FVG):** a 3-bar imbalance — a gap the fast middle candle leaves — that price supposedly returns to and uses as support/resistance, then continues in the gap's direction.
- **Order Block (OB):** the last opposing candle before a strong move; price supposedly respects it on the revisit.
- **Market bias:** only take longs in an uptrend / shorts in a downtrend (HTF direction).
- **The relationship (the actual ICT trade):** enter when price returns to an FVG *sitting on an order block*, *in the direction of the market bias* — the confluence is supposed to be the high-probability setup.

## Setup
- **Markets:** SPY/QQQ/IWM · **Timeframes:** 5m & 15m RTH, 2019–2026 · **Entries:** first retrace into the FVG gap (shallow) or the OB candle (deep), next-bar open, direction = setup direction; window 09:45–15:30.
- **Bias filter:** price vs session VWAP at entry. **Exit:** same-day close (honest hold-to-EOD dollars, not a bracket). **Cost:** 5bp.

## Results (pooled, hold-to-EOD, net 5bp)
| variant | n | win | exp/trade | drift | day-block CI | null p |
|---------|---|-----|-----------|-------|--------------|--------|
| FVG alone (5m) | 66,868 | 46% | −0.044% | −0.003% | [−0.052,−0.037] | 1.00 |
| FVG + bias (5m) | 41,860 | 47% | −0.041% | −0.005% | [−0.058,−0.023] | 1.00 |
| OrderBlock alone (5m) | 16,338 | 45% | −0.043% | −0.001% | [−0.054,−0.031] | 1.00 |
| OrderBlock + bias (5m) | 7,950 | 47% | −0.031% | −0.005% | [−0.057,−0.007] | 1.00 |
| **FULL FVG+OB+bias (5m)** | 7,950 | 47% | **−0.031%** | −0.005% | [−0.054,−0.006] | 1.00 |
| (15m mirrors: all −0.039% to −0.060%, win 43–46%, null 0.98–1.00) | | | | | | |

## Findings
- **Every variant is negative** net of 5bp, on 8k–67k trades. Well powered, unambiguous.
- **Win rate is BELOW 50%** (43–47%) — the "support/resistance respect" doesn't happen more than half the time in dollars; these zones get run through about as often as they hold.
- **No directional information:** null p ≈ 1.00 everywhere — the setups do no better than random same-direction entries.
- **The confluence does NOT beat the parts:** FULL (FVG+OB+bias) = −0.031%, identical to OB+bias — stacking the three just reduces trade count at the same losing edge. The "relationship between the three" adds nothing.
- **Market bias helps marginally** (−0.031% with bias vs −0.043% without) — trading with the trend trims the loss slightly (consistent with "don't fight the drift"), but does not create a positive edge.

## Why it fails (and why retail believes it works)
FVG/OB/bias are repackaged support/resistance + trend-continuation — the same price-action that has died ~20 times in this lab. Measured honestly as hold-to-horizon dollars, they're a sub-50% coin flip that bleeds the spread. The widespread belief that they "work" comes from (1) **bracket geometry** — pairing them with a tight target and wide stop manufactures a high *hit rate* with negative expectancy (the illusion this lab exists to reject), and (2) **cherry-picked chart examples** / survivorship. There is no edge in the dollars.

## Lesson
The ICT/Smart-Money-Concepts family (FVG, order blocks, market structure bias, and their confluence) has **no tradeable hold-to-horizon edge on SPY/QQQ/IWM** — negative expectancy, sub-50% win, no better than random, confluence inert. Confluence of correlated price-action signals is still price-action. **Final verdict: KILL.**
