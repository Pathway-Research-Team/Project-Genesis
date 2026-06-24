# FINAL REPORT — Intraday Strategy Discovery on SPY / QQQ / IWM
### Research Lab, 2026-06-17 · Verdict: **NO TRADE (intraday)**

**Mission:** find a tradeable intraday strategy with a 75–85%+ win rate **AND** positive expectancy after costs that beats a fair benchmark. Win rate alone rejected; dollars are the only judge.

**Data:** real Polygon minute bars, SPY/QQQ/IWM, 2019-06 → 2026-06 (+ daily back to 2004/2010 for the overnight decomposition). Every test labeled by honest hold-to-horizon / hold-to-EOD **dollars**, net ≥5bp round-trip, with day-clustered (block-bootstrap) CIs, random-entry nulls, drop-best-year, and per-ticker checks.

---

## Headline conclusion
After **8 strategy families tested directly** (covering all 15 required archetypes), **0 intraday strategies survive.** Intraday *direction* on these liquid index ETFs is, to the resolution of 7 years of data, a **coin flip that loses to the spread** — in continuation, reversal, and mean-reversion form, and it does not reappear when conditioned on volatility/gap regime. The structural reason is established: **~2/3 of the index equity premium accrues overnight; the regular session is the leftover.** The only positive-expectancy effects found are **overnight** (off-mission). **A clean "no trade" is the correct, honest result — no weak system is forced.**

---

## A. TRADEABLE candidates
**None.** No strategy cleared positive net-of-cost expectancy **and** beat its same-window benchmark with a day-clustered CI excluding zero **and** held per-ticker/per-year — let alone hit a 75–85% win rate.

## B. WATCHLIST candidates (promising but NOT the mission)
1. **Overnight effect** (buy MOC / sell next MOO). +10.7%/yr gross, 55% win, ~half B&H drawdown; the structural finding that explains every intraday kill. *Off-mission* (overnight, 55% win), cost-fragile (negative @5bp, +5–8%/yr @1–2bp), pure beta-timing. → `watchlist/2026-06-17_overnight-effect-decomposition.md`
2. **Intraday-momentum → overnight carry** (up-by-2pm → hold overnight). **+0.068%/t net 5bp** (day-block CI [+0.013, +0.123] excludes 0), **beats unconditional overnight** by +0.060% (edge CI excludes 0), survives to 10bp, maxDD −17%, 6/8 yrs +. The strongest dollar lead found. *Off-mission* (overnight, 54% win), best-of-16-cells (multiple-testing fragile), MOO slippage unmodeled, 2020-inflated. → `watchlist/2026-06-17_intraday-momentum-overnight-carry.md`
3. *(carried, ML, not deterministic)* **V6 high-confidence bucket** (prob≥0.75) — ~81–90% OOS win on the traded target; underpowered for ≥80% certification, dollar figures are proxy (no options data). *(prior cycles)*

## C. KILLED candidates (with the exact failing gate)

| # | Strategy (file) | TF | Result | Gate failed |
|---|---|---|---|---|
| 1 | Hourly rule-family sweep (9 archetypes ×{3h,6h}) | 1h | 0/18; win 49–57%; best cells < drift | beats-B&H/drift (the "86–90%" CSV is `tp.5/sl2` bracket geometry) |
| 2 | 5m Opening-Range Breakout / Failure | 5m | exp −0.034/−0.056%, null p≈1.0 | exp ≤ 0; zero directional info |
| 3 | VWAP reclaim/loss + support/reject (8 cells) | 5m/15m | exp −0.034/−0.070%; shorts worse-than-random | exp ≤ 0 net cost |
| 4 | Inside-bar / NR7 continuation | 5m/15m | expansion real (76–86%) but direction-agnostic | exp ≤ 0; null p≈1.0 |
| 5 | Intraday oversold snapback to VWAP | 5m/15m | **65% win but −0.050%/t**; paired-EOD diff CI ~0 | exp ≤ 0 — the small-target illusion, live |
| 6 | Late-day / power-hour continuation (intraday) | 5m | exp −0.030/−0.053%, **null p=1.0** (anti-predictive) | exp ≤ 0; afternoon mean-reverts into close |
| 7 | Regime-conditioned ORB (vol/gap buckets) | 5m | no positive-CI bucket; HIGH-vol/gap significantly negative | conditional edge absent (reverse of catalyst thesis) |
| 8 | Failed-breakdown/breakout reversal (prior-day levels) | 5m/15m | exp −0.030/−0.054%; short null p=1.0 | exp ≤ 0; stop-run reversal is a coin flip too |

## Required-archetype coverage map (all 15)
| Archetype | Covered by | Verdict |
|---|---|---|
| Trend continuation after pullback | #1 (pullback_strength), #6 | KILL |
| Vol contraction → expansion | #4 (inside-bar/NR7) | KILL (mechanism real, direction-agnostic) |
| Inside-bar continuation | #4 | KILL |
| Opening-range breakout | #2, #7 | KILL |
| Opening-range failure | #2 | KILL |
| VWAP reclaim | #3 | KILL |
| VWAP rejection | #3 | KILL |
| Gap continuation | #1 (4a_gap_continuation) | KILL |
| Gap fade | #1 (4b) + prior OGF (~69%) | KILL |
| Intraday oversold bounce | #5 + prior hourly RSI | KILL |
| Intraday overbought continuation | #3 (VWAP-loss short), #6 short | KILL (anti-predictive) |
| High-volume breakout after compression | #4 + #1 (breakout_compression) | KILL |
| First pullback after trend confirmation | #1 (pullback_strength) | KILL |
| Late-day continuation | #6 | KILL |
| Reversal after failed breakout/breakdown | #8 | KILL |

---

## Why every intraday directional test died — the unifying mechanism
1. **Direction net of cost is ≈ a coin flip** (win 42–57%, avgW ≈ avgL, random-entry null p ≈ 0.5–1.0 everywhere).
2. **The only persistent intraday signal (drift) is smaller than the 5bp spread**, so frequency turns cost decisive.
3. **The premium lives overnight** (close→open), not intraday — so any session-only directional bet is sampling the flat part of the curve. The honest **null model for any intraday strategy is now "just hold overnight,"** which an intraday edge must beat (none did).
4. **High win rates are bracket geometry** — small target + big stop manufactures 65–90% win with ≤0 dollars; the paired bracket-vs-hold-to-EOD diff CI is ~0 every time (proved live in #5).

## What was explicitly NOT yet done (honest gaps)
- ~~**1-minute** timeframe: not separately run...~~ **CLOSED 2026-06-17 → KILL (verified, not assumed).** Frequent 1m mean-reversion (every RSI<thr bounce): **gross ≈ 0** (+0.001% to −0.012%/t), negative net at 2/5/10bp in all 9 cells, 5.7–31.7 trades/day (overtrading drag ~85bp/day at 17 tr/day × 5bp); first-of-day 1m ORB stays a coin flip (49% win, null p≈1.0). Direction does not hide at finer resolution; frequency only amplifies cost. → `killed/2026-06-17_1minute-timeframe-overtrading.md`. **All five timeframes (1m/5m/15m/1h/4h) are now formally covered.**
- **Options translation:** no options pricing/IV data exists in-repo; all dollar figures are underlying-move proxies. A directional edge that doesn't exist in the underlying cannot be rescued by options.
- **Non-directional volatility capture** (straddle-like exploitation of the real contraction→expansion mechanism): conceptually open but blocked by the no-options-data caveat.

## Recommendation
1. **Do not deploy any intraday directional strategy** on SPY/QQQ/IWM — the edge is not there.
2. **Pursue the overnight leads off-mission**: properly model MOC/MOO auction slippage, apply multiple-testing deflation to the intraday-momentum→overnight carry, and run a purged/embargoed walk-forward. If the carry's edge survives deflation, it is a real (overnight) strategy — just not the 75–85% intraday one requested.
3. **For a genuine high-win-rate intraday target, the only path that has ever reached the zone is the calibrated ML extreme-bucket** (V6, on watchlist) — which needs ~1 more year of live data to certify and honest options-pricing data to translate to dollars. Deterministic price-action rules are exhausted.

*Standing verdict: **NO TRADE intraday.** Re-open only if (a) new data (options/IV, intraday breadth, order-flow) is added, or (b) the overnight carry survives multiple-testing deflation as an explicitly overnight product.*

---

## Addendum — 2026-06-17: re-open condition (b) RESOLVED → CLOSED
The intraday-momentum→overnight-carry "selection edge" (recommendation #2 / the 2nd off-mission lead) was
**prosecuted with its pre-registered tests** (`ml/experiments/prosecute_overnight_carry_20260617.py`) and
**KILLED**:
- **Multiple-testing deflation:** across the 8-cell overnight family, **White's Reality Check (correlation-aware FWER) p = 0.132 → not significant.** (Bonferroni 0.008 would pass, but the max-stat Reality Check is the correct test for "best of a correlated family" and it governs; the discrepancy is flagged honestly.)
- **True out-of-sample split:** select best cell on 2019–2022 (in-sample edge **+0.108%/t**), validate untouched on 2023–2026 → **edge collapses to +0.009%/t, CI95 [−0.036, +0.056], p = 0.34** — the edge **vanishes out-of-sample.**
- Ex-2020 stays +0.043%/t full-period but is carried by 2019/21/22; MOO slippage leaves the tradeable raw return at +0.018%/t (+5bp extra), negative on the dead OOS half.

**Conclusion:** the carry's apparent alpha-over-overnight was an early-regime + best-of-family artifact. Afternoon
momentum adds **no tradeable value** over simply holding overnight. The only surviving positive-dollar effect is
the **plain unconditional overnight beta** (watchlist: real, but 55% win, cost-fragile, off-mission). → demoted file
`killed/2026-06-17_intraday-momentum-overnight-carry.md`. **Both re-open conditions tied to existing data are now
closed; the NO-TRADE-intraday verdict stands, and re-opening now requires genuinely new data.**
