# REJECTED — NSE-0004: post-capitulation options-convexity (bought calls on non-constructive lower-band events)

**Hypothesis:** post-capitulation realized upside convexity on SPY (deep oversold below a non-rising 200d) exceeds the convexity priced into executable SPY options → express non-constructive lower-band mean-reversion events via bought calls (defined-risk, positive-skew instrument matching a positive-skew signal).

**Status: REJECTED at Phase-1 gate (2026-07-17). Options branch closed — no ThetaData option history obtained, no pricing tests, no tenor optimization.**

**Why rejected (clean close-based distribution, 35 non-constructive events):**
1. **The motivating statistic was corrupted.** The "+30.9% average MFE" that suggested positive skew was a single bad-tick artifact (see `data-quality-incidents.md` DQI-0001, SPY 2004-08-05 high +928%). Median MFE was 4.0%.
2. **Clean terminal-return skew = −0.33 (NEGATIVE).** No positive realized upside convexity in the population; the left (crash) tail dominates.
3. **Extreme concentration:** top-1 event = 34% of total return, top-3 = 76%, top-5 = 107% — excluding the 5 best rebounds the remaining 30 events average −0.12%.
4. **Rebounds too slow for short-tenor bought calls:** only 31% of 90-day MFE realized within 30 calendar days; full realization needs ~90 days → short calls expire before the rebound (+ IV-crush + theta on a slow, negatively-skewed move).

**Caveat preserved (honest):** negative underlying skew does not mathematically prove *every* long-option structure must fail (options transform payoffs). But the evidence does not justify the research cost or further hypothesis expansion. NSE-0004 preserved as a rejected hypothesis; do not re-open under the current premise without new, non-corrupted evidence of priced-vs-realized convexity mispricing. → next: NSE-0005 (risk-governance), not options.
