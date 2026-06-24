# Aggressive Plan — targeting ~100%/yr with hard safeguards (0DTE SPY put spread)

**Date:** 2026-06-20 · Script: `ml/experiments/premium_plan.py` (account-level sim on the SURVIVOR's real trades).
**Goal:** push the validated 0DTE put-spread edge toward ~100%/yr **without removing defined risk**, using sizing + an automated circuit-breaker + an IV filter + a tail hedge. Honest about what the model can and cannot protect.

## The plan
1. **Engine:** 0DTE SPY bull-put-spread, ~0.30% OTM, $5 wide. **Defined risk always — never naked.**
2. **IV filter:** only trade when **prior-day VIX > 17** (rich premium). Raises expectancy +0.146 → **+0.211 $/sh** (real, point-in-time, no look-ahead). Trades ~half the days.
3. **Sizing:** **6% of account at max-risk per day** (the "~100%" lever).
4. **Circuit-breaker (AUTOMATED, non-discretionary):** halve size at −15% drawdown, **stop at −25%** until recovered. This is what caps the crash.
5. **Tail hedge:** spend ~1.5%/yr on far-OTM SPY puts / VIX calls (modeled as a drag; insures the gap the breaker can't catch).
6. **Event de-risk:** cut size into FOMC/CPI (dates cached).

## Modeled results (SPY, 2022–2026, real fills, net of hedge drag, breaker ON)
| Risk/day | CAGR | maxDD (in-sample) | maxDD (15-day synthetic crash) |
|---|---|---|---|
| 2% | +29% | 7% | 24% |
| **4% (safeguarded)** | **+68%** | 13% | 26% |
| **6% (target ~100%)** | **+114%** | 18% | 26% |
| 10% | +151% | 26% | 27% |

The breaker holds the *modeled* crash drawdown near ~26% even as CAGR scales — that's the safeguard working in the model.

## What the model CANNOT protect you from (read this twice)
1. **No real crash is in the sample.** SPY daily 0DTE only exists since 2022; there is no 2020 (−34%/mo) or 2018-Feb (VIX 50) in the data. The "+114%" and the "26% crash DD" are from a **crash-free period**. Forward return will be **lower** and forward drawdown **higher**.
2. **Front-loaded gap risk.** The breaker reacts to *end-of-day* drawdown. A single −10/−12% day hits at **full 6% size before the breaker trips** = −6% in one day; two such days back-to-back = −12% before it engages. The model's smooth 26% assumes the crash isn't front-loaded into one or two gap days. A real crash often is.
3. **The IV filter walks you toward crashes.** High VIX = rich premium, but high VIX is also *where crashes happen*. Selling more aggressively when VIX is high means you're most exposed exactly when the tail bites. In-sample those high-VIX stretches (2022) didn't crash; forward, some will.
4. **Breaker discipline + recovery drag.** It only works if it's automated and obeyed, and stopping at −25% means you sit out the post-crash period when premium is richest — capping the rebound the backtest credits you.

## Honest bottom line
- **~100%/yr is reachable in the modeled world** at 6% daily risk with these safeguards — this is NOT the same as the no-safeguard suicide sizing I warned about; the automated breaker genuinely caps the modeled tail.
- **But the model's tail is synthetic and crash-free.** The residual, real risk is a front-loaded vol event producing a **−30% to −50%+ drawdown** (or worse if the breaker slips). That risk is the *price* of the 100%; it is not eliminated, only bounded-on-paper.
- **The defensible, sleep-at-night version is ~4% risk → ~68% CAGR (rich-IV) / ~40% (all days), ~15% drawdown.** Already far above the 15% base, and far more robust to the unmodeled crash.

## Mandatory before any real capital
1. **Paper-trade 2–3 months** — live through a losing streak first.
2. **Automate the circuit-breaker** in code (not willpower).
3. **Buy the tail hedge from day one** (the gap protection the breaker can't give).
4. **Start at 2% sizing**, scale to 4% only after the breaker and hedge are proven live; treat 6% as a ceiling you earn, not a start.
