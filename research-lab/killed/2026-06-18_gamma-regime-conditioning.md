# Gamma-Regime Conditioning of Intraday Direction — ACTIVE / IN-PROGRESS (not a verdict)

**Date:** 2026-06-17 · **Status:** ACTIVE — preliminary (SPY-heavy), GEX backfill still running toward ~1000 days
Scripts: `ml/experiments/gex_history.py` (backfill, running), `ml/experiments/gamma_regime_20260617.py` (test).
Data: **Theta Data options (LIVE)** → daily dealer-GEX per ticker; intraday 5m from Polygon.

## Plain-English thesis
Options dealers hedge their gamma. When dealers are **short gamma (negative GEX)** they must buy as price
rises and sell as it falls — which *amplifies* moves → the day **trends**. When dealers are **long gamma
(positive GEX)** they do the opposite → they *dampen* moves → price **mean-reverts / pins**. So the day's
dealer-gamma sign should predict whether intraday momentum continues or fades — the first *exogenous* regime
signal the lab has had (everything prior was price-only). This is the data-shopping-cart's #1 hypothesis,
unblocked now that real options data is live.

## Setup
- **Markets:** SPY/QQQ/IWM · **Timeframe:** intraday 5m, decision at 11:00 ET → hold to close.
- **No-lookahead regime:** classify trading day *t* by the EOD GEX of day *t−1* (known before *t* opens).
- **Trade:** at 11:00, neg-gamma day → **follow** the morning move (dir = sign(11:00 − open)); pos-gamma day → **fade** it. Exit at close. Cost 5 bp.
- **Mechanism check:** corr(morning move, rest-of-day move) by regime — should be >0 (trend) in neg-gamma, <0 (revert) in pos-gamma.

## Preliminary results (PARTIAL DATA — SPY 207 days 2022–2026; QQQ/IWM only 17 days each so far)
**Mechanism:**
| regime | n | corr(morning, rest) | hypothesis |
|--------|---|--------------------|------------|
| NEG-gamma | 169 | **+0.147** (trends) | NEG > 0 ✓ |
| POS-gamma | 72 | +0.099 (still mildly trends) | POS < 0 ✗ (predicted reversion) |

**Trade (net 5 bp):**
| cell | n | exp/t | win | CI95 |
|------|---|-------|-----|------|
| NEG-follow | 169 | **+0.039%** | 54% | [−0.138, +0.202] (spans 0) |
| POS-fade | 72 | −0.070% | 49% | [−0.226, +0.094] |
| NEG-fade (ctrl) | 169 | −0.139% | 41% | [−0.303, +0.025] |
| POS-follow (ctrl) | 72 | −0.030% | 44% | [−0.184, +0.132] |

## Honest read so far
- **Directional hint, underpowered:** NEG-follow is positive (+0.039%/t, 54% win) and beats its own fade-control (−0.139%) — consistent with "negative gamma → trend." But the **CI spans 0** (n=169, SPY-only) — not significant.
- **The clean hypothesis is only half-right:** positive-gamma days are *less* trending but **not** mean-reverting in this sample, so the POS-fade leg loses. The gamma sign appears to *modulate the degree of trending*, not flip it to reversion.
- **Even the best case is off-mission:** a 54% win, ~+0.04%/t edge is **not** the 75–85% target, and it's marginal net of cost.

## What's pending before any verdict (do NOT grade yet)
1. **Finish the GEX backfill** to ~1000 days (running in background, 2022-06→2026-06; QQQ/IWM still at 17 days — pooled result is currently SPY-only in disguise).
2. Full battery on the complete sample: day-block CI that **excludes 0**, random-direction null, **year-by-year**, **per-ticker (QQQ/IWM must replicate SPY)**, and a **GEX-threshold neighborhood** (sign cut vs magnitude terciles vs a dead-zone around 0).
3. Compare against the standing null ("just hold overnight") and the plain unconditional intraday drift.

**Provisional lean:** likely WATCHLIST at best (real-but-small, off the win-rate mission) — but it is the
first exogenous regime signal with a positive directional hint, so it earns a full, properly-powered test
rather than a price-only-style kill. **No verdict until the backfill completes.**

---

## DEEPER SPY CUT — 2026-06-17 (championship lens: expectancy × reward:risk, by gamma magnitude)
Script: `ml/experiments/spy_gamma_deep_20260617.py`. SPY only, 381–421 GEX-days, decision times 10:30/11:00/12:00,
gamma split into terciles (T1 most-negative … T3 most-positive). **CRITICAL DATA CAVEAT (found this run):** the GEX
history is **221 days of 2022 + 173 of 2023 + only ~27 across 2024–26** — the backfill fills date-order and has
only reached end-2023. **So this cut is a 2022–2023 (bear + recovery) sample, NOT representative.** Re-run required
once the backfill reaches 2024–2026.

Findings on the 2022–23 sample:
- **Mechanism does NOT match theory.** Trend (corr morning↔rest) is strongest in the **MIDDLE** gamma tercile (T2 +0.12 to +0.21), not the most-negative tercile (T1 +0.02 to +0.05) the dealer-gamma story predicts; most-positive (T3) ≈ 0. The clean "most short-gamma → trends hardest" prediction fails here.
- **No tradeable edge yet.** Across every decision time × tercile × selectivity cut, **not one cell has a day-block CI that excludes 0.** Best points were T2-follow +0.058%/t (CI [−0.10,+0.22]) and T1+weak-morning +0.117%/t (CI [−0.08,+0.30]) — both span 0, and the second contradicts the "A+ = strong morning" idea.
- **No natural asymmetry.** avgW/avgL ≈ 0.9–1.0 (symmetric) in every bucket — there is no built-in reward:risk skew for a "let winners run" exit to exploit. Championship-style asymmetric payoff would have to come from a trailing exit on genuine trend persistence, and the persistence (autocorr ≈ +0.05) is too weak.
- **The earlier +0.039% NEG-follow hint did NOT replicate** in the deeper cut (T1-follow @11:00 is −0.051%). It was noise.

**Updated provisional lean:** more skeptical — on the 2022–23 sample the gamma directional edge is weak/absent and theory-inconsistent. BUT the sample is regime-skewed (no 2024–25 bull-trend data), so **still no verdict** — the full-sample re-test is the deciding move. If 2024–2026 also shows no CI-excludes-0 edge → KILL.

---

## TRAILING-STOP / LET-WINNERS-RUN EXIT — 2026-06-17 (championship-style asymmetric exit)
Script: `ml/experiments/spy_gamma_trail_20260617.py`. SPY, n=593 days (now incl. 2024: 101 days — bull market — plus 2022/2023; 2025 still filling). Trend-follow the morning move at 11:00, manage with a chandelier trailing stop (trail 0.3/0.5/0.75/1.0%), exit on stop or close. By gamma tercile, net 5bp.

**Definitive result — the trailing stop confirms there is no trend to harvest:**
- It **does** create asymmetry: reward:risk rises from ~0.9 (hold-to-close) to **1.1–1.46** with trailing. Mechanically it cuts losers fast and lets winners run, exactly as intended.
- But **expectancy stays ≤ 0 in every cell** because win rate falls by the exact offsetting amount (e.g., T1 short-gamma: R:R→1.2–1.29 but win→29–41%, exp −0.063% to −0.079%, all CI<0 or ~0). T3 long-gamma all negative. Only T2 (mid, theory-inconsistent) is marginally positive and CI spans 0.
- **This is the random-walk signature:** on a path with no real trend persistence, a trailing stop only trades win-rate for reward:risk with zero net effect minus cost. The fact that expectancy is pinned at/below 0 across ALL trail distances AND gamma buckets is strong evidence intraday SPY direction is ~random even conditioned on dealer gamma.

**Lean now: KILL** (the gamma-directional idea, including the championship trailing-exit form). The trailing stop was the cleanest possible test of "do winners run on trend days" and the answer is no. **Final confirmation pending only 2025 coverage** (backfill filling); if 2025 matches 2022/2023/2024 (it almost certainly will), grade KILL and move the file.

---
## FULL-SAMPLE KILL — 2026-06-18 (team-review rank #1, gamma_pinning_20260618.py on all 950 SPY days)
Re-ran on the COMPLETE 950-day SPY GEX history (backfill done; the "incomplete sample" caveat is resolved).
- **Range-compression MECHANISM confirmed real & monotone:** T1neg range 1.60% > T2mid 1.21% > T3pos 0.87%. Pos-gamma days are genuinely calmer (vol IS predictable).
- **Reversion (the tradeable claim) REFUTED:** pinning predicts pos-gamma (T3) → negative ext-reversion corr; actual T3 corr = **+0.052** (wrong sign). Fade-extension scalp: **NO tercile CI excludes 0** (T3pos −0.025% [−0.079,+0.028]; ALL −0.021%). IS-best cell (T1neg) does NOT confirm OOS (+0.14% but CI [−0.13,+0.47]).
- **Verdict: KILL.** Gamma predicts RANGE/vol (real, OOS-robust) but NOT a tradeable intraday direction/reversion edge. The last mission-aligned intraday lead is closed on full data. Vol-predictability could only feed a non-directional structure (straddle-buy already killed; premium-sell is thin/near-miss).
