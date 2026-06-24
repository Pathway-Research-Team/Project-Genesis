# V6 High-Confidence Signal → 0DTE Options Dollar Edge (SPY/QQQ/IWM)

> ## ⛔⛔⛔ TIME-OPTIMIZATION SWEEP 2026-06-20 — confirms the kill is STRUCTURAL, not a tuning problem
> User asked: don't accept 11am/2pm — OPTIMIZE the decision/entry time so the edge is capturable. Ran a 4-phase multi-agent workflow (23 agents): diagnostic move-profile + a leakage-safe parameterized walk-forward harness (`ml/experiments/time_sweep_lib.py`, `time_sweep_run.py`) sweeping **10 decision times × 2 exits**, each trained fresh on the ALIGNED capturable target (sign(exit − price_T), features ≤ T), 2021-2026, then adversarially verified.
> **RESULT — no decision time works. Tradeoff curve (exit=close), pooled SPY/QQQ/IWM:**
> | decision | high-conf n | capturable dir-acc | $exp/trade (net 2bp) | CI95 |
> |---|---|---|---|---|
> | 10:00 | 928 | 53.8% | +0.063% | [−0.005,+0.134] spans 0 |
> | 10:30 | 890 | 52.0% | +0.043% | [−0.035,+0.129] |
> | 11:00 | 885 | 53.8% | +0.060% | [−0.007,+0.128] spans 0 |
> | 11:30 | 909 | 53.0% | −0.025% | [−0.087,+0.033] |
> | 12:00 | 965 | 52.0% | +0.040% | [−0.012,+0.091] |
> | 13:00 | 1046 | 56.8% | +0.028% | [−0.024,+0.077] |
> | 14:00 | 841 | 52.7% | +0.030% | [−0.012,+0.074] |
> | 15:00 | 914 | 51.5% | +0.003% | [−0.029,+0.034] |
>
> The model is confident on ~25-31% of days at EVERY time, but capturable direction is 51-57% (coin flip vs the 51-55% always-up base rate) and **dollar CI spans 0 at every close-exit cell**; per-year signs flip incoherently (2023/2025 negative wherever 2022/2024 positive = absence-of-edge fingerprint). The only CI-excludes-0 cell in the whole grid is **12:00/+90m at −0.045%/trade (significantly NEGATIVE)**. **0 cells survived adversarial verification.**
> **MECHANISM (diagnostic, signed move by segment on high-conf days):** the edge is structurally PRE-decision — EARLY: open→10:00 = **+0.6% every year (t≈37)**, then every post-10:00 segment flat (|t|<2); LATE: the big 12:00→14:00 drift (+0.5%) is BEFORE the 14:00 decision AND label-coincident with the close>11:00 reference. By each model's honest decision bar the move is over; the residual is a martingale. Entering earlier = re-introducing the exact ~59-min decision-bar leak that retracted the SURVIVOR.
> **VERDICT: the signal-traded-late trap is STRUCTURAL and permanent for this model — confirmed across the full feasible time grid. NO-TRADE-INTRADAY holds at the ML-model level.** (One weak-prior follow-up the diagnostic flagged — a fresh model deciding at 11:00 for the 11:00→14:00 drift — was effectively covered by the 11:00 sweep cell: dead, CI spans 0.) Artifacts: `ml/experiments/time_sweep_*.py`, `.cache/timesweep_*.json`.

> ## ⛔ CORRECTION / RETRACTION — 2026-06-19 (options walk-forward)
> **The SURVIVOR verdict below is RETRACTED. The 0DTE-options dollar edge was a LEAKY 2026-only artifact and does NOT generalize.**
> - **Decision-bar leak found:** the "10:00 decision" used the hourly bar that CLOSES at 10:59 — ~59 min of lookahead vs the 10:00 option entry. Verified: a published 0.198 prob flips to 0.703 cut off honestly at 9:59. Leak inflates: EARLY 2026 direction acc 88.2% (leaky) → 80.9% (honest); high-conf bucket 186 (leaky) → 94 (honest).
> - **Honest options walk-forward 2021–2025: LOSES every year** (EARLY hold pooled −9.0%, trailing-stop −9.8%; LATE pooled −17.7%), incl. the 2022 bear. The +59%/trade was 2026-only AND leaky.
> - **Boosters were 2026 artifacts:** trailing-stop honest win 40–52% (neg expectancy every year), not 82%; A&B "97%" was a leaky-2026 direction figure, negative as a LATE-option dollar edge.
> - **What SURVIVES (honestly):** the **LATE-head DIRECTION accuracy** under honest timing — **81–88% high-conf every year 2021–2026 incl. 2022 bear (83.3%)**. The EARLY-head honest direction is BORDERLINE (72–82%, often <80%, thin SPY buckets). The options-dollar convexity around the direction edge is NOT established out of sample.
> - **VERDICT (initial): KILL the 0DTE-options dollar expression; WATCHLIST the direction edge** pending an honest underlying re-test. Report `reports/2026-06-19_SURVIVOR_v6-highconf-direction.md` RETRACTED.
>
> ## ⛔⛔ FINAL VERDICT 2026-06-20 — KILLED. The durable direction accuracy is NOT monetizable (signal-traded-late at the model level).
> Honest UNDERLYING (shares, no theta) test, enter at the true decision price (10:00 early / 14:00 late) → close, net 2bp, across 2021-2026 (`ml/experiments/.cache/wf_preds_{early,late}_*_honest.parquet`):
> - **LATE head: direction acc 82-88% every year, but DOLLAR win only ~49% and expectancy ~ZERO** — pooled −0.010%/t, CI [−0.035,+0.013] (spans 0); NEGATIVE & CI-excludes-0 in 2023 (−0.048%) and 2025 (−0.053%); net 5bp −0.040%. Does NOT reliably beat always-long-same-window.
> - **EARLY head: same** — acc 74-81%, dollar expectancy pooled −0.008%/t, CI [−0.070,+0.051], net 5bp −0.038%.
> - **MECHANISM (the kill reason):** the model's target is anchored to an EARLY reference (close>open / close>11am) and the edge is FRONT-LOADED right after that reference. By the honest signal/entry time (10:00 / 14:00) the predictable move has already happened; the capturable residual (entry→close) is a near-martingale (~49% dollar win despite ~84% direction acc). We already proved a model trained on the capturable target (close>10:00) finds ZERO high-conf days. So there is NO honest, capturable intraday DOLLAR edge — the accuracy is real but it's accuracy about a move you can't trade.
> - **This is the program's standing NO-TRADE-intraday verdict, now proven at the ML-model level across 6 years.** The V6 model looked like the exception; honestly evaluated it is the same illusion (accuracy ≠ dollars when the move precedes the entry). → MOVED to killed/. Direction accuracy is a real fact (possible use as context/feature elsewhere) but the intraday dollar strategy is DEAD.

**Date:** 2026-06-18 · **Verdict:** ~~SURVIVOR~~ → **RETRACTED → WATCHLIST (direction edge only); options-dollar expression KILLED** (see correction above). Original text below preserved for the record.
The dollar translation (via REAL Theta option prices) of the V6 ML extreme-bucket — the only approach that ever reached the 75–85% zone. Scripts: `ml/extract_v6_preds.py`, `ml/experiments/v6_options_sim_20260618.py`.

## Plain-English thesis
The V6 model outputs a probability SPY/QQQ/IWM closes up. On the ~half of days it's **highly confident** (prob≥0.75 or ≤0.25), it's right on direction ~74–88%. Trade only those days: buy the predicted-direction 0DTE option at the 10:00 decision, sell at the close. The model supplies the direction; the option's convexity supplies the payoff asymmetry (capped loss = premium, big upside).

## Setup
- **Signal:** V6 deployed model, high-confidence early-session calls, OOS holdout 2026-01-01..06-10 (~110 decision days, 185 high-conf calls: 124 calls / 61 puts), extracted via the exact serving path (`evaluate_intraday`).
- **Entry:** 10:00 ET (the real decision time — NOT the open; entering at the open would be trading a signal you don't have yet). **Exit:** session close (~15:55).
- **Underlying test:** long/short at 10:00 → close. **Options test:** buy ATM 0DTE call/put at 10:00 (real ask), sell at close (real bid). Real bid-ask paid.

## Results
**Underlying (honest 10am entry, net 1bp):** 74% win, **+0.37%/trade**, CI [+0.28%, +0.46%] (excludes 0), per-ticker SPY +0.29% / QQQ +0.45% / IWM +0.36%, beats naive-long by +0.24% (real direction skill, not drift). Note: ~half the raw label-edge is consumed by the 10am entry (open→10am move you can't capture); the 10am→close half is real.

**0DTE OPTIONS (real Theta prices, buy ask @10:00 / sell bid @close), n=185:**
| metric | value |
|--------|-------|
| Win rate | 56% (theta kills small-correct days) |
| **Expectancy / trade** | **+59.5%** (CI [+37.5%, +83.2%]) |
| avg win / avg loss | +165% / −76% (loss capped at premium) |
| Median trade | +23.3% |
| Breakeven win rate | ~32% (model delivers 56% → big margin) |
| Per $1,000 | ≈ +$595 / trade |
| Per ticker | SPY +67%, QQQ +70%, IWM +43% |

**Robustness (within the holdout):** drop top-5 winners → +45%; top-10 → +35%; top-20 → +17% (NOT lottery-carried). **Positive every month** (Jan +8% to Jun +158%), positive even in the two sub-50%-win months (convexity). Best trades +588/622/639%, worst −100% (capped).

## Why this passes where ~25 others failed
It's not a deterministic rule (all coin flips) — it's an ML model combining many features, and on the subset where they align it has genuine direction skill (~74% tradeable). Options convexity then converts a modest direction edge into a large dollar expectancy because you only need ~32% of option trades to win and the model delivers 56%.

## Why WATCHLIST, NOT survivor (the binding caveats — do not deploy)
1. **ONE out-of-sample period** (2026 H1, ~110 days, 185 trades, 6 months — a generally favorable year). Robust within it, but one regime.
2. ~~**Leaked-weight deployed model.**~~ **RESOLVED 2026-06-18 — de-leak test PASSED.** ml-engineer retrained all 3 intraday models with the leak-free OOF weighting (guard test 4/4, feature parity 10/10) → staging. De-leaked vs leaked high-conf accuracy essentially identical (SPY 88.5 vs 88.2, QQQ/IWM identical to the digit; per-day prob drift mean 0.0002, 1 high-conf flip, 0 label mismatches — the 4 members are near-equally accurate so leaked vs clean weights both ≈ equal). **Re-ran the exact options test on the clean model: +59.0%/trade, win 55.9%, median +22.6%, CI [+36.6,+82.9] — reproduces the leaked +59.5% to the digit.** The dollar edge is REAL, not a leak artifact. (Caveat: only the EARLY head was re-scored; late/swing heads may have had more leak leverage — out of scope here.)
3. **Win-rate not certified for power** — per-ticker direction CIs don't clear 80% (could be ~71%); ~1yr more live data needed for certification.
4. **All backtest.** The pre-registered live gate (from `intraday-model-honest-baseline`): extreme-acc ≥0.80, pop ≥30, day-block CI-low ≥0.70 on ≥2/3 tickers, beat B&H net of real options cost, beat random-drop null (p<0.05), not drift, judged on DOLLAR CI-low>0. R13 live ledger is accruing.
5. **Execution realism** — $1k fills at the touch, but 0DTE close-bid exits in fast tape can be worse than quoted.

## MODEL B (late head) also tested 2026-06-19 — a SECOND tradeable signal
The late head (Target B: close>11am, decided at 14:00 ET) traded honestly (enter 2pm → close), de-leaked models, 202 high-conf days:
- **Underlying:** LABEL acc 84.7%; **tradeable 63% win, +0.145%/trade**, CI [+0.086,+0.207] (excludes 0), all tickers +. Weaker than model A (74%/+0.37%) — the 2pm entry leaves only ~2h; most of the predictable move (11am→2pm +0.31%) is gone before you act, capturable 2pm→close +0.155%.
- **0DTE options (buy ATM @14:00, sell @close):** win 52.5%, **+64.1%/trade**, median +9.2%, CI [+37.3,+93.5], ~+$641/$1k, survives drop-top-10 (+30%). Per ticker SPY+73/QQQ+47/IWM+73. As good as model A's +59% because 2pm options are CHEAPER (less time premium → more % move per $).
- **Profile:** real but LUMPIER than A — 52.5% option win (≈coin flip), edge is ENTIRELY convexity-driven; rests on the 63% underlying direction edge being durable. A is the more reliable (74% underlying buffer); B adds a SECOND, independent ~2pm trade (different time of day → combinable for ~2 trades/day).
- Same caveats as A: one OOS period, all backtest, win-rate not power-certified, needs walk-forward + live. Files: `ml/extract_v6_late.py`, `ml/experiments/.cache/v6_preds_late_deleaked.parquet`, `v6_opt_entries_late.parquet`.

## Refinement tested & REJECTED (2026-06-18): "tradeable-aligned" target
Hypothesis: train the model on the move you actually capture — target = (close > 10:00 price) instead of (close > open) — to lift the honest 74%. **Result: it HURTS, decisively** — the aligned model produced **0 high-confidence days** on the whole holdout (probs clustered at ~0.5, max 0.71, never hit 0.75), overall ~48–53% (coin flip). `ml/experiments/train_intraday_v6_aligned.py`, leak-verified.
**The mechanism (key insight):** the model's edge is **front-loaded into the open→10am move** (opening drive / gap dynamics — the first 30–60 min carries the strong, learnable signal). The close-vs-open model's 74% tradeable win is the **residual** of that early-session signal *surviving into the close* — NOT a prediction of the last 6 hours. Strip the open→10am part out of the target and the remaining 10am→close horizon is ~a martingale, so the model honestly reports ~0.5 and never trades. **Conclusion: the close-vs-open model traded at 10am IS the right tool; 74%/+59% is roughly the honest ceiling for this entry. The aligned re-target can't beat it.** (Reassuring for honesty: the de-leaked ensemble does not manufacture confidence it lacks.)
**Open refinement (not yet tested):** since the edge lives in open→10am, entering EARLIER (e.g. 9:45) would capture more of it — but with less morning info, so lower accuracy. An entry-time vs accuracy tradeoff worth a future test.

## Decisive next steps (in order)
1. **De-leaked intraday retrain** → re-run this exact options test on the clean model. If the dollar edge survives (even reduced), it's real. ← highest priority.
2. **Live paper-track** the high-conf → 0DTE-option trade on the accruing R13 predictions.
3. Certify the win-rate with accumulated live data; run the full pre-registered gate on dollars.

**Final verdict: WATCHLIST — the program's first mission-meeting candidate; the de-leak test (the biggest risk) is now PASSED, so the edge is confirmed real on the backtest. Remaining gate before capital: LIVE paper-tracking + win-rate power certification (still one OOS period, still backtest). This is the lead to advance to live.**

## ⭐ WALK-FORWARD VALIDATION — 2026-06-19 — THE DURABILITY GATE PASSED
ml-engineer ran a true walk-forward: for each year 2021–2025, retrain the model on all prior data only, test on that year (leak-clean — feature parity 0.00 diff, chronological purged split). EARLY high-conf direction accuracy (close>open):
| Year | SPY | QQQ | IWM |
|---|---|---|---|
| 2021 | 85.2% | 86.1% | 87.9% |
| **2022 BEAR** | **83.1%** | **86.7%** | **82.2%** |
| 2023 | 85.5% | 83.8% | 91.0% |
| 2024 | 80.8% | 85.9% | 87.4% |
| 2025 | 86.5% | 88.2% | 87.1% |
| 2026 H1 | 86.2% | 87.6% | 86.0% |

**ALL 15 walk-forward folds clear 80% (min 80.8%, mean 85.8%, 11/15 ≥85%). The 2022 bear cleared on all three tickers. 2026 is NOT a fluke — it sits squarely in the band.** The high-confidence direction edge is REAL and DURABLE across regimes. This was the binding gate; it passed.

## OPENING-RANGE-DRIVE FEATURE — REJECTED (the discipline working)
The feature I proposed (which looked +2.8pp on 2026) was tested on the walk-forward: mean **−0.47pp** across 15 folds, net-positive in only 1/5 years. WHY: `or_momentum` is **bit-identical to the existing `first_hour_return`** (the model already had it); `or_position`/`or_breakout` correlate 0.5–0.7 with existing features → redundant. The 2026 "+2.8pp" was a single-window artifact that did NOT generalize (contradict-accuracy was actually HIGHER than confirm in 5/15 folds). As a feature AND as a gate: **do not adopt.** Good catch by the walk-forward — caught a redundant/overfit add before it shipped.

## VERDICT UPGRADE → SURVIVOR (the program's first)
The V6 high-confidence DIRECTION strategy passed the major backtest gates: positive expectancy net cost, beats naive-long, ~88% high-conf vs ~54% base rate (not random), **durable across 5 years + 2026 incl. the 2022 bear**, all 3 tickers, simple & tradeable. → **SURVIVOR — worth LIVE paper-tracking.**
**Honest scope of the claim:** the DIRECTION model is walk-forward-validated. The **0DTE-options expression (+59%/trade) and the win-rate boosters (trailing stop 82%, A&B agreement 97%) are still 2026-ONLY** — they follow from the validated direction edge (convexity math is regime-independent) but are NOT separately walk-forward-validated and their params were tuned on 2026. NEXT: (1) pull 2021–2025 option prices and walk-forward the OPTIONS dollar edge + boosters; (2) LIVE paper-track on R13. Validation logged to `docs/OFFICIAL/ARCHITECT_LOG.md`.

## STATUS AFTER DE-LEAK (2026-06-18): one major caveat cleared
- ✅ **Not a leak artifact** (de-leaked options edge = +59.0%/trade, reproduces +59.5%).
- ⏳ **Still ONE OOS period** (2026 H1) — robust within it (every month +, survives top-20 drop) but one regime.
- ⏳ **Still all backtest** — the binding pre-registered LIVE gate must be passed on accruing R13 predictions (extreme-acc ≥0.80, pop ≥30, dollar CI-low >0, beat B&H net options cost + random-drop null).
- ⏳ **Win-rate power** — per-ticker direction CIs clear 0.70 but not certified ≥0.80; ~1yr live data.
**Next: stand up live paper-tracking of the high-conf → 0DTE-option trade; accumulate live outcomes toward certification. Promotion to capital only after the live gate.**
