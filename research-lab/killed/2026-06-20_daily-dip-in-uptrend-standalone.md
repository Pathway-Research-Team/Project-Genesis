# Daily Dip-in-Uptrend — STANDALONE KILLED (overlay/feature thread only) — 2026-06-20

**Signal:** buy when Close>SMA200 (uptrend) AND z20=(Close−SMA20)/STD20 < −2 (≈2σ oversold dip), hold 10 trading days. Honest entry = D+1 OPEN (you only learn the signal at D's close). Full gauntlet via the `daily-dip-in-uptrend-gauntlet` workflow (9 agents). Harness: `ml/experiments/daily_dip_lib.py`, `daily_dip_run.py`, `daily_dip_gate3_null.py`; data Polygon adjusted daily 2003-09-10..2026-06-18 (covers 2008/2020/2022).

## Verdict: KILLED as a standalone strategy (fails the two binding gates). Only residual = an unproven deployment-overlay / ML-feature thread.

## Gauntlet
| Gate | Result | Headline |
|---|---|---|
| 1 expectancy-cost | **PASS** | +0.70%/trade SPY (QQQ +1.02, IWM +1.04) net 2bp; 10d hold makes cost immaterial (breakeven ~72-106bp). Real POSITIVE dollars. |
| 2 beats buy-and-hold (CRUX) | **FAIL** | Single-position timer LOSES B&H on Sharpe 0/3 (SPY 0.36 vs 0.56), CAGR 2.1% vs 9.1%, total +59% vs +632%. In cash ~87% of the time; smaller DD (−18% vs −56%) is a cash-parking artifact, NOT alpha. RPDE 7.83bp vs 11.04bp. |
| 3 random-entry null | **FAIL (decisive)** | The prior p=0.0002 was an **IID artifact** — the 161 "trades" are ~71 overlapping dip episodes counted as independent. Autocorrelation-honest nulls: block-bootstrap p=0.223, episode-dedup p=0.285. **The dip-specific excess is statistically indistinguishable from plain uptrend drift.** The +0.70% is DRIFT, not dip-timing skill. |
| 4 year-by-year | PASS | Spread across years (SPY 13/21+), survives dropping best year, not a 2008/2020 rebound artifact. (But this just means the drift is consistent.) |
| 5 multi-ticker | MIXED | Raw dollars generalize (6/9 incl TLT/GLD = it's just drift everywhere) but only 2/9 beat B&H Sharpe. |
| 6 param-neighborhood | MIXED | Robust smooth island (not overfit) — but 0/36 well-populated cells beat B&H CAGR (best 4.6% vs 9.1%). |
| Prosecution (edge-prosecutor) | **KILLED standalone** | Leakage clean (z/SMA recompute to 1e-9, entry strictly D+1); bracket-illusion confirmed removed; costs realistic. BUT regime-honesty FAILS: excess lives only in the 2013-2019 bull (2004-2012 NEGATIVE −0.70%, 2020-2026 +0.20%); 21% of entries break SMA200 in-hold averaging −2.46% (falling knives at uptrend edges); survival across bears is non-participation, not skill. `still_standing=False`. |

## The two corrections to the prior belief (MEMORY was wrong)
1. **The "+0.8%/trade" was a D-close-basis number.** Honest D+1-open entry = **+0.70%** — the missing +0.16% is the overnight gap after the dip (mean +0.137%) that you CANNOT capture (you only learn the signal at D's close).
2. **The "beats random uptrend day p=0.0002" was an IID-resampling ARTIFACT.** Dips cluster into ~71 episodes; under an autocorrelation-honest null the dip excess is p=0.22 — **indistinguishable from drift.** The dip-timing edge we believed was real is NOT statistically established.
3. The famous "88% win" was always the TP/SL **bracket geometry** (B&H beats the bracket); honest raw 10-day hold wins ~63%. Track dollars, not win-rate.

## What's NOT killed (the only residual, unproven, low-prior)
- **Deployment overlay:** if already 100%-invested, tilt/add exposure on dip days (its faint +per-day-deployed edge on SPY/IWM could matter only as a tilt within an always-invested book). Untested.
- **ML feature:** hand the dip flag to the V6/R13 system as a feature, not a trade.
Neither is a validated edge — they are leads, not survivors.

## Bottom line
The daily dip-in-uptrend was the lab's last-standing "real edge." Honestly tested, it is **positive-dollar DRIFT, not timing skill**: it loses to buy-and-hold on every risk-adjusted measure, and its dip-specific excess vanishes under an autocorrelation-honest null. The lab now has **no validated standalone tradeable edge, intraday or daily** — the durable, positive dollars on these names are simply buy-and-hold / overnight drift, which is beta, not alpha.
