# KILLED — Regime-Conditioned Opening-Range Breakout (the "trend-day catalyst" hypothesis)

**Date:** 2026-06-17 · **Verdict:** KILL (no regime bucket flips positive; high-vol buckets significantly negative)
**Closes the strategic-note #1 remaining intraday lead (regime/vol conditioning).** Script: `ml/experiments/regime_orb_20260617.py`

## 1–2. Name & plain-English thesis
**Regime-conditioned ORB.** The standard rescue for a dead breakout: "it only fails because I trade it every day — breakouts only *trend* when there's a catalyst (a big gap or a wide, high-volatility open); on quiet days they chop." If true, the opening-range breakout — killed unconditionally — should turn **positive inside the high-volatility / big-gap regime**. Test whether intraday direction is hiding inside a regime that pooling washes out.

## 3–4. Timeframe / tickers
5-minute RTH bars, 15-min opening range; SPY/QQQ/IWM, 2019-06 → 2026-06 (5,265 breakout trades).

## 5–9. Rules
- **Strategy:** 15m-OR breakout, signed continuation, enter next-bar open, **exit same-day close** (honest intraday). Net 5bp.
- **Regimes (known at entry, no look-ahead):** `R_or = OR_size/ATR14_daily` (opening expansion); `R_gap = |Open−prevClose|/ATR14_daily` (overnight gap). Terciles LOW/MID/HIGH (full-sample thresholds — an *existence* test; causal thresholds can only do worse).

## 10–16. Results — net of 5bp

**Bucketed by opening-range expansion (R_or):**
| Bucket | n | Win | exp/t | CI95 | PF | yrs+ |
|---|---|---|---|---|---|---|
| LOW | 1755 | 51% | −0.019% | [−0.067%, +0.029%] | 0.94 | 5/8 |
| MID | 1755 | 51% | −0.002% | [−0.053%, +0.051%] | 0.99 | 4/8 |
| **HIGH** | 1755 | 49% | **−0.108%** | **[−0.183%, −0.040%]** | 0.76 | 1/8 |

**Bucketed by overnight gap (R_gap):**
| Bucket | n | Win | exp/t | CI95 | PF | yrs+ |
|---|---|---|---|---|---|---|
| LOW | 1755 | 48% | −0.048% | [−0.102%, +0.006%] | 0.86 | 1/8 |
| MID | 1755 | 52% | +0.007% | [−0.054%, +0.065%] | 1.02 | 6/8 |
| **HIGH** | 1755 | 50% | **−0.088%** | **[−0.161%, −0.017%]** | 0.79 | 2/8 |

**HIGH-R_or bucket per ticker:** SPY −0.140% [−0.228, −0.053], QQQ −0.060% [−0.160, +0.041], IWM −0.125% [−0.224, −0.037].

## The verdict on the hypothesis — **refuted, and reversed**
- **No bucket has a positive expectancy with a CI excluding 0.** The best (MID gap, MID R_or) straddle zero.
- The **HIGH-volatility / HIGH-gap buckets are significantly *negative*** (CI entirely below 0) — the **opposite** of the catalyst thesis. On big-gap / wide-open days the breakout buys the extreme of an already-overextended move that **mean-reverts** (consistent with the late-day mean-reversion and oversold findings).
- **Reverse it?** Since high-vol breakout is significantly negative, *fading* it is gross-positive — but the 2× cost wedge eats it: fade net ≈ +0.008%, day-block CI ≈ [−0.11%, +0.03%] (straddles 0). Not tradeable.

## 23–26. Null / year / ticker / parameter
Random-direction null is implicit (win ~49–52%, CI straddles/below 0). No single year carries any bucket; the HIGH bucket is 1–2/8 years positive. Per-ticker: no ticker shows a positive-CI HIGH bucket. Two regime axes × three terciles — none survive.

## 27–28. Final verdict / grade
**KILL.** Regime-conditioning does not resurrect intraday directional edge. **Grade: Kill.**

---

## Lesson learned
This was the last serious hope for an *intraday* edge: that direction is regime-dependent rather than absent. It is **absent** — and in the high-volatility regime it's mildly *anti*-predictive (extended opens mean-revert). Conditioning on a vol/gap catalyst does not help; it hurts. Combined with 5/5 naked-directional kills and the overnight-effect structural result, the mission's intraday directional edge is **not there**. The only place conditioning *added* value was on the **overnight** segment (see [[lateday-continuation-kill-overnight-carry]]). Standing mission verdict: **NO TRADE intraday.** Next loop step is to write the final `/reports` no-trade report and pivot remaining effort to the overnight watchlist (off-mission but the only real dollars).
