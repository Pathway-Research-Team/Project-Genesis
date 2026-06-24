# Option Order Flow (aggressive call/put buying) → SPY direction

**Date:** 2026-06-18 · **Verdict:** KILL (no directional edge; one nominally-significant cell is a multiple-testing artifact)
Prompted by user: "I thought we had options order-flow already" — **correct.** We had tested *equity* order flow (SPY tape); this is *option* order flow, genuinely untested. Data: Theta `option_history_trade_quote` (option trades + NBBO at trade time). Scripts: `option_flow_20260618.py` (pull), `option_flow_test_20260618.py` (test).

## Thesis
Informed traders express directional views in options (leverage). Aggressive call-buying = bullish, put-buying = bearish. Net bullish option flow might LEAD the underlying — information the share tape doesn't carry.

## Setup
- **Market:** SPY, full 0DTE chain. **Data:** 40 days, ~1.5M option trades/day, 87% aggressor-classifiable by quote rule (price≥ask=buy, ≤bid=sell).
- **Signal:** net bullish flow = Σ(aggressor_sign × call_sign × size) per 5-min bucket (and premium-weighted variant), normalized by option volume.
- **Test:** does flow at bucket t predict SPY's next 15/30 min? IC + extreme-decile forward return + day-block CI + **1-bar execution-lag control**. Same framework as the equity-flow test (for direct comparison).

## Results
- **IC is small and NEGATIVE (contrarian), not positive:** flow→fwd15 −0.018, flow→fwd30 −0.076, lagged −0.035; premium-weighted −0.016. So heavy call-buying mildly *precedes down* moves (the flow gets faded) — NOT "smart money leads up." Same sign/character as equity order flow (IC≈−0.07).
- **Trade WITH the flow (bullish→long): every decile CI spans 0** at 15m, 30m, and lagged. No edge.
- **Fade the flow:** of ~10 cells tested, exactly ONE is nominally significant — fade extreme premium-weighted put-buying (heavy put-buying → go LONG) = +0.045%/30min, CI [+0.010, +0.116]. **But 1 significant cell out of ~10 at 95% is the expected false-positive count (~0.5) — statistically indistinguishable from noise.** Asymmetric (only put side), 40 recent days.

## Why KILL
Aggregate option order flow does not lead SPY direction. The IC is weakly contrarian (like equity flow) and too small; trading with it fails, and the single fade cell that's nominally significant is fully explained by multiple testing (1 of ~10) — the same best-of-family pattern that died under White's Reality Check for the overnight-carry. No mechanism-backed, deflation-surviving edge.

## Lesson / residue
The data WAS available (corrected an earlier imprecision — we don't need to "acquire" option flow). Tested properly, aggregate 0DTE option flow is another weak contrarian signal, not a directional lead. **Residue worth a proper prosecution IF revisited:** "fade extreme aggressive put-buying → long" has a plausible mechanism (fear-spike capitulation / vol-crush rally, related to the real dip-in-uptrend edge) — but it needs a much larger sample + White's Reality Check across the cell family + IS/OOS split before it's anything but a noise candidate. Base rate (every prior best-of-family cell died OOS) is unfavorable. **Final verdict: KILL** (put-fade flagged as a noise-candidate, not a lead).
