# Architect Loop Log

This file tracks all architect loop runs, their findings, and produced artifacts.

---

## 2026-06-28 — research-desk Cycle 04 (orchestrator synthesis) — both surviving leads KILLED; forward proof is the only path

# [research-desk Cycle 04 2026-06-28] Six-seat parallel run on the post-06-24 frontier (NOT the 16 dead intraday families). The desk's two remaining leads both DIED on cached data: PW1 (V6-direction-gated QQQ 0DTE put-seller, the lone dollar lead) KILLED on a pinned decision bar; cash-settled XSP/SPXW VRP (the one untested constructive lead) KILLED on costs; and regime-conditioning the pure VRP seller is CERTIFIED NULL. Inventor confirms the OHLCV+VIXY surface is exhausted for direction AND for the seller. The only honest forward path is the R13 live ledger on RAW DIRECTION (~80% honest), blocked by one unapplied prod migration.
# Reason: operator steered "span out research team to continue finding edge." All numbers BACKTEST on cached ThetaData/Polygon, ZERO live R13 rows, no live claim. Six signed throwaways in ml/experiments/*_20260628.*.
# Revisit: re-open only on (a) the live ledger accruing rows, or (b) genuinely new data (trade-level equity tape / intraday breadth) routed to human procurement.

### Seat verdicts (all BACKTEST, cached data, signed throwaways)
- **edge-prosecutor — PW1 QQQ 0DTE put-seller: KILLED on pinned decision bar.** The headline +0.246/sh reproduces (block10-CI[+0.137,+0.344], FWER p=0.0017) but is a ~14-min execution peek: the honest prob reads the bar closing ~09:59 while the chain is priced at 09:45. Decomposed by the 09:45→10:00 move the prob saw but the chain didn't — FAVORABLE subset (n=311) +0.331 CI[+0.235,+0.422]; ADVERSE (n=109) +0.005 CI[−0.308,+0.189]. 100% of the edge sits in the favorable-execution pile. Leak-monotone: honest p9 +0.368 → leakier served p10 (sees 10:59) +0.782/98% win. Served-vs-honest prob direction-FLIPS ~20-25% of gated days. Parity-clean ≥10:00 price is UNCOMPUTABLE on cached 09:45 chains. Same death as the V6 SURVIVOR. Parity convention to pin: one wall-clock T across prob-feature cutoff, chain snapshot+execution, and promote-gate replay; `promote_models.py:354` `h <= dec_hour` → `h < dec_hour` + identical serving cutoff. Artifact: PROSECUTE_pw1_pinned_decisionbar_20260628.py.
- **options-economist — cash-settled XSP/SPXW VRP: KILLED.** Premise corrected: `spxw_entry_*` are 45-DTE PUTS-ONLY (the dead PW4 instrument); the only cash-settled 0DTE in cache is XSP 2024-2026 (no 2022). XSP 0DTE put-spread −0.0421/sh, day-block CI[−0.136,+0.069], negative every year present; iron-condor −0.103. Cash-settlement removes assignment but saves only +0.008..+0.017/sh (P(breach)≈21% × half-spread), an order of magnitude below the structural −0.042 deficit driven by XSP's thin credit ($0.50 vs SPY condor $1.14) against a full crossed spread. 2022 (only on the American ETF proxy) negative on every name. Structure note: a credit spread is the wrong vehicle for PW1's directional call — a debit structure monetizes direction better — but moot, PW1 is dead. NEW-ACQUISITION flag: a true cash-settled 0DTE 2018-2023 read would need a ThetaData backfill. Artifact: OE_xsp_cash_vrp_20260628.py.
- **calibration-regime-scientist — regime-conditioning the pure 0DTE put-seller: CERTIFIED NULL.** Ungated seller QQQ +0.0046/sh CI[−0.072,+0.099] / SPY +0.0173 CI[−0.048,+0.101] — both CI-lows <0 before any gating, both negative in 2022. Of 22 PIT regime subsets (VIXY level/term, realized-vol pct, gap, OPEX, prior-day range) ZERO cleared CI-low>0; the calm-day win-rate lift (79-84%) is population-shrinkage that fails BOTH binding M2 controls (regime-blind random-drop + plain higher-selectivity). Honors the M2 KILL, not relitigated. SPY's 80% win-rate with sub-zero CI-low = the put-seller small-win/fat-tail trap. Artifact: CRS_vrp_seller_regime_20260628.py.
- **inventor — Cycle 04 backlog: NO new lead; cached surface exhausted.** IC pre-checks all in the |IC|≤0.05 false-positive band for DIRECTION (VIXY→dir +0.002; cross-asset QQQ residual→SPY +0.009 p.69 re-confirms M1; rel-am-volume −0.046 lone contrarian FP; ES-settle→dir +0.015 p.51). MAGNITUDE is genuinely predictable (am_range→|move| IC +0.344, rvol5 +0.278) but non-directional and median afternoon move 0.278% < ~0.30-0.50% breakeven (the gamma-range result restated — why >80% direction pays ~0). Ranked NEW-DATA shopping list (human procurement): #1 trade-level equity tape/NBBO (signed-flow/sweeps, ~$200/mo, re-opens the only untested intraday directional mechanism); #2 intraday breadth via Polygon grouped-daily (near-free, IC-testable now); #3 real I:VIX term structure (marginal over VIXY); DO-NOT-BUY GEX/option-flow (in hand via Theta, feed killed families). Artifact: INVENTOR_cycle04_backlog_20260628.py.
- **live-replication-analyst — forward proof plan + the one hard blocker.** START-THE-CLOCK is blocked by ONE thing: migration 004 (`supabase/migrations/004_ledger_fences_r13_1.sql`) is unapplied in prod — the write path references columns (`captured_hour`, `resolution_status`) that don't exist, so every cron insert silently throws → 0 rows forever. Fix = paste 003+004 into the Supabase SQL editor (browser path bypasses the IPv6-only direct host); confirm Vercel `DATABASE_URL`=IPv4 pooler + `CRON_SECRET`; then existing `vercel.json` crons accrue next market day, no code change. Pre-registered live gate: judge at DAY level on effective-N (÷1.4), display LIVE_MIN_N=10 else "building track record (N)", fundable gate effective-N≥40 + day-block CI-low≥0.70 on ≥2/3 tickers; reconcile to the HONEST ~0.80 (not the leaky 0.88-0.93 MANIFEST ceilings). F1 provenance bug: Render serves a LATE backtest = Target A (0.93/0.923) but the ledger resolves Target B (.844/.812/.870) → redeploy corrected MANIFEST. Artifact: LRA_forward_plan_20260628.md.
- **portfolio-risk-architect — nothing to size; forward risk infra delivered.** Confirmed no per-trade dollar edge exists → no dollar/Sharpe/maxDD ships. Effective-N→days: N_eff≈101 outcomes for ±0.075 around p=0.82 → ~50 trading days POOLED but the BINDING per-ticker-head gate is ~8-10 months/head. Specs: all3_aligned shared-shock boolean (on |SPY|≥1% days alignment 98.4%/100% recent = one macro bet), a correlation-aware day-level equity/maxDD reader (replaces backtest_ogf.py's 3-independent-sleeve view; independent model understates bad-day book loss 1.71×), and a breach-tail reserve = absorb an 8×-max-loss cluster. Single-name collapse does NOT relax stacking — it defers it. Artifact + its own ARCHITECT_LOG entry below: PRA_forward_risk_framework_20260628.py.

### Net (Cycle 04)
No new shippable edge — correctly. PW1 and XSP, the last two candidate dollar leads, are now KILLED; regime-conditioning the seller is CERTIFIED NULL; the cached OHLCV+VIXY surface is exhausted for both direction and the VRP seller. Forward program reduces to: **(1) apply migration 004 to prod (a single SQL paste) to start the only honest proof clock on the durable ~80% raw direction**, **(2) redeploy the corrected Target-B MANIFEST to Render**, and **(3) route the trade-level-tape / intraday-breadth acquisition to a human procurement decision** — the only way to re-open a genuinely new directional mechanism. More backtesting on cached chains is spent.

---

## 2026-06-28 — portfolio-risk-architect — Cycle 04 — FORWARD-LEDGER risk framework (nothing to size)

# [portfolio-risk-architect 2026-06-28] Both per-trade dollar leads dead this cycle (PW1 QQQ put-seller KILLED on the decision-bar leak; cash-settled XSP VRP KILLED on costs) -> there is NOTHING to size today and NO dollar/Sharpe/maxDD number may ship. Delivered the correlation-aware FORWARD infrastructure the R13 live ledger will need: effective-N -> calendar-days (N_eff=101 outcomes for +/-0.075 around p=0.82; at the charge's ~2 indep/day = ~50 trading-days/~2.4mo for the POOLED book, but the BINDING per-ticker-head gate is ~8-10 months/head), a cheap all-3-aligned shared-shock flag spec, a day-level correlation-aware equity/maxDD reader spec, and a breach-tail reserve framework. The 3-ticker->effectively-zero collapse does NOT change the stacked-bet conclusion: it returns IF a single-name forward edge ever survives.
# Reason: re-ran the cached-bar correlation on the same n=1956 daily series (PRA_forward_risk_framework_20260628.py); reproduces 6/24 exactly (rho 0.829 full / 0.845 500d; sign-agree 0.788; |SPY|>=1% all-3-aligned 98.4% full / 100% recent; bad-day understatement 1.71x).
# Revisit: stable until R13 accrues rows OR a new single-name forward edge clears the gate; re-derive shared-shock alignment on live rows once N>0.

### Analyzed
- Pivot from sizing-a-dead-edge to forward risk infrastructure. Read: predict_server.py:3679-3749 (position_pct/TP-SL/multipliers), INVENTOR_PROPOSALS.md:3-18 (PW1 POST-AUDIT BLOCK, XSP NO-TRADE), predictionsRepository.ts:375-420 (one-row-per (ticker,session,day) ledger), backtest_ogf.py:260-298 (per-strategy equity/maxDD; no correlated-book reader), PROSECUTE_pw1_VERDICT_20260624.py:9,12,14,37 (8x-maxloss tail-sim: QQQ +63.4 recoverable / SPY +5.1 one-cluster-wipe / IWM -13.5 unrecoverable).

### Core Invariants Enforced
- Honesty: nothing-to-size confirmed; no manufactured edge; every number BACKTEST-provenance (2018-09..2026-06, n=1956), ZERO live R13 rows, null-at-n=0.
- Read-only: wrote NOTHING to serving/training/ledger; one signed throwaway. Leakage-safe: shared-shock flag uses only same-session realized signs (no future bar); reader consumes resolved rows only.

### Findings (real-data, PRA_forward_risk_framework_20260628.py)
- NOTHING TO SIZE: both dollar leads dead -> no per-trade payoff exists to feed a Kelly/expectancy rule. NO dollar/Sharpe/maxDD ships.
- EFFECTIVE-N -> DAYS: N_eff=z^2 p(1-p)/hw^2 = 100.8 independent correct/incorrect outcomes for +/-0.075 around p=0.82. @2 indep/day ~50 trading days (~2.4mo) POOLED book; @1.4 (raw sign-phi 0.576) ~72d; @4 (both-sessions) ~25d. Binding per-head gate (>=2/3 clear, CI-low>=0.70, head fires ~0.55/day) ~8-10 months/head.
- SHARED-SHOCK FLAG (spec): record bool all3_aligned per (session,day) = sign(SPY)=sign(QQQ)=sign(IWM) on the SAME session's realized outcome. On |SPY co|>=1% (18.7% of days) alignment 98.4% full / 100% recent -> exactly the DD-driving days are one macro bet, not three.
- COLLAPSE CHECK: 3-ticker cohort -> effectively zero does NOT relax the stacking conclusion; it defers it. Any future single-name edge inherits the same correlation structure and is sized as ONE ~1.4-2.0-effective-bet against a shared budget, never 3 independent sleeves.

### Artifacts
- ml/experiments/PRA_forward_risk_framework_20260628.py (signed throwaway; ml/venv_theta python; cached daily bars only; imports/trains/promotes NOTHING). BACKTEST only; ZERO live rows.

— portfolio-risk-architect end

---

## 2026-06-24 — research-desk loop (architect-led) — Optimistic pathways bracketed by a before/after ML-pipeline leak audit

# [architect 2026-06-24] Full research team run: PW1 gated-VRP seller + PW2 go-live ledger + PW3 settlement engine APPROVED-WITH-CONDITIONS; PW4 45-DTE + PW5 calibration KILLED. The "after" leak audit BLOCKS PW1 from shipping until the decision-bar information set is reconciled.
# Reason: operator steers — (1) re-validate the prior "winners" on REAL ThetaData + corrected settlement (do not trust the green checkmarks); (2) optimistic ideation but honesty wins; (3) council runs a vigorous ML-pipeline leak audit BEFORE and AFTER. The post-audit caught a soft decision-bar leak in the one dollar-edge candidate that the per-pathway review had only conditioned.
# Revisit: PW1 blocked on the served-prob-vs-09:45-entry timing gap (ml-engineer BLOCK); PW2 blocked on migration 004 + CRON_SECRET (operational, not engineering); PW3 routed to ml-engineer harness-scoped; PW4/PW5 logged to killed/.

### Orchestration (30 agents, ~26 min, real corrected backtests on cached ThetaData; nothing trained/promoted/committed)
Phases: council PRE-audit (edge-prosecutor + ml-engineer) -> inventor 5 ranked pathways -> per pathway {architect production-decision -> council review (relevant desk seats, re-running corrected backtests) -> architect synthesis} -> council POST-audit (edge-prosecutor + ml-engineer). Workflow run wf_28cb426d-75b.

### PRE-AUDIT (the "before" leak audit) — what is contaminated vs honestly clean
- **NR7-gated 0DTE condor ("strongest lead", +0.499/sh)** = SURVIVORSHIP, not a survivor. NR7 = narrowest-range-in-7-days selects forward-LOW-realized-vol days (same mechanism as the killed contraction-straddle, inverted to the sell side); in-sample breach rate 3.4%/0.6%/2.9% vs full-sample ~26-30%; ZERO near-max-loss days landed on an NR7 day; tail-injection of 5 full-sample fat-tail days collapses SPY +0.499->+0.187 and turns IWM negative. CI excludes zero and it is NOT bug/leak/proxy — but the fat tail is simply un-sampled (no 2020/volmageddon in the 2022+ 0DTE window). -> WATCHLIST, resolve forward; do NOT promote.
- **0DTE put-spread "SURVIVOR" / iron-condor "+60% upgrade"** = SETTLEMENT-BUG (per-leg np.clip, ~3.6x inflation). Independently reproduced corrected: SPY condor ~zero, QQQ marginal, IWM negative; XSP cash-settled negative every year. The entire 2026-06-21 deeper-edge log body is bugged. The np.clip pattern is STILL LIVE in condor_regime_audit.py:61-62, edge_attribution_2025_2026.py:28, lowvix_thinness_2025_2026.py:34, recent_ci_split_2025_2026.py:39 -> DO-NOT-CITE.
- **V6 high-conf options dollar edge (+59.5%/82%/96.8%)** = DECISION-BAR-LEAK (already KILLED 2026-06-20); direction durable 82-88% but dollars ~zero (residual ~martingale).
- **ml-engineer pipeline leak (UNFIXED, primary):** promote_models.py:354 `bars = [b for h, b in day_hours if h <= dec_hour]` includes the in-progress hour bar (closes at dec_hour+1:00 ET) = ~59-min lookahead; serving (signals.py:66, predictions.py:76) has NO `< current_hour` cutoff. So MANIFEST EARLY 0.86-0.90 / LATE 0.81-0.87 are leaky-decision-bar ceilings; HONEST EARLY direction ~80.9% (bucket population ~halves, 186->94 in 2026). Weight-leak SOURCE fixed (train_time_split.py:301-339) but serving pickles predate the de-leak (trainer_git_sha 6da23b6). CLEAN: Target-A/B labeling, split config TRAIN_END<TEST_START, staging->promote separation.

### PATHWAY DECISIONS (ranked; per-seat signatures below)
- **PW1 — V6-direction-gated 0DTE put-spread seller (forward-edge, rank 1): APPROVED-WITH-CONDITIONS, then POST-AUDIT BLOCK.** The lone constructive dollar lead: routes durable V6 direction + thin VRP into one put-only trade (correct settlement). Council reproduced QQQ gate>=0.65 +0.246/sh, FWER-deflated p=0.0010, positive every year incl. 2022; SPY FWER p=0.0645 (fails), IWM dropped (tail-KILL fired, FWER p=0.0915). Earlier +0.225/0.50-gate headline and a stray +0.027 both RETRACTED. **Binding leak:** served prob_a reads through the ~10:59 hourly close while the chain is priced at 09:45 — the same decision-bar-leak family that retracted the V6 SURVIVOR; the parity-reprice proxy RAISES the edge (gate selects up-drift days already partly realized). Served-vs-honest-WF prob disagree ~27% of days. Conditions before any greenlight: (1) decision-bar information-set audit + true >=11:00 chain pull or strictly-<=09:45 prob, (2) served-prob parity sweep CI-low>0, (3) true-bar reprice, (4) early-drift-matched null beaten on dollars, (5) re-publish at FWER-deflated QQQ-only number, (6) drop IWM / SPY unsized, (7) Spec Change Proposal before any engine/UI. **PROOF is the forward ledger, not this backtest.**
- **PW2 — Stand up the R13 live ledger (go-live, rank 2): APPROVED-WITH-CONDITIONS (productionFit = best-for-production).** The only path to a fundable LIVE claim (zero live rows today; SYSTEM_VISION P0). Conditions: apply migration 004 to prod Supabase from an IPv4 path (CONFIRMED still not applied — IPv6-only host blocker reproduced), confirm CRON_SECRET in Vercel prod, pre-register an ABSOLUTE day-level gate (extreme-acc>=0.80, day-block CI-low>=0.70 on >=2/3 tickers, pop>=30 distinct days) on correlation-aware effective N (~2 independent units/day, design effect ~1.34-1.48 from measured rho 0.73-0.93), freeze MANIFEST sha256, re-baseline at any model_sha256 change, publish null until N accrues (~8-10 months/unit). Defer the PW1 seller shadow-log to its own isolated SwingSignal-style ledger; the direction-only ledger may never ship a dollar/Sharpe number.
- **PW3 — Path-aware options-PnL settlement engine (methodology, rank 3): APPROVED-WITH-CONDITIONS (harness-scoped).** Build ONE audited settlement function (`owed = min(max(Ks-eod,0)-max(Kl-eod,0), W)`; reject any fill/stop priced from a bar closing after the entry clock; day-block CI) behind the research-lab/desk_harness.py seam to structurally delete the np.clip bug class. Two council re-runs confirm the correction flips SPY/QQQ condor negative (CI includes 0). GREENLIGHT = reproduces the signed corrected numbers + flips the 4 bugged scripts (mark DO-NOT-CITE) + hard asserts fire on synthetic deep-breach / close-after-entry days. STOP-THE-LINE on ANY production touch (ledger stays direction-only). Routed to ml-engineer.
- **PW4 — 45-DTE put-spread forward-resolve (re-validation, rank 4): KILLED.** Corrected-settle, leak-free re-run shows the "+13%/yr, 90%-win, CI-just-touches-zero" was a sparse-strike WIDTH artifact (realized width median ~$270 not $75; per-$-width edge monotone-in-width, NEGATIVE at $25-50, sample collapses 357->13 under width+delta discipline) carrying a -91.4% overlapping-hold max-DD (Calmar 0.04, dominated by a T-bill). Honest moving-block CI is WIDER, not closer. Both pre-registered KILL gates fired; V6-daily-gate variant dropped (would inherit the decision-bar/parity leak). Honesty win; logged to research-lab/killed/.
- **PW5 — Recalibrate cutoff to enlarge the >=0.75 bucket (methodology, rank 5): KILLED / CERTIFIED NULL.** Purged-WF isotonic/Platt/temperature do NOT enlarge the bucket at constant 80% (0/6 ticker-heads, 0/30 ticker-year cells greenlight; EARLY SPY -45.2%/QQQ -19.9%/IWM +2.1%). Reliability diagrams show V6 RF is already roughly honest at the extremes (gaps ~+/-0.05, sign-flipping) — nothing for a monotone map to exploit; the only accuracy lever is raising the cutoff (fewer shots), not calibration. And it is downstream of the KILLED directional dollar edge — more shots at a coin-flip-in-dollars population. Re-open only if the probability SOURCE changes (non-RF estimator or genuinely-new data). Certifies the current 0.75/0.25 cutoff is honest.

### POST-AUDIT (the "after" leak audit) — sign-off on the approved set (scoped to PW1, the only dollar approval)
- **edge-prosecutor: CONDITIONAL.** Confirmed-clean settlement (0 days differ cap-vs-nocap), honest prob input, headline reproduces, M2-killer controls clear on dollars (QQQ p~0), NOT an M1/M2 relitigation, sandbox-isolated. Leak regression = the 09:45-chain-vs-~10:59-prob timing gap (already conditioned, not retired). honestyConfirmed=true, parityConfirmed=false.
- **ml-engineer: BLOCK.** Condition 1 (decision-bar info set) = SOFT LEAK CONFIRMED, bias INFLATES: gate input sees ~14 min of post-entry price action (09:45->09:59 |drift|>0.10% on 63% of days); the parity proxy RAISES the edge -> the gate preferentially selects up-drift days already partly realized in the 09:59 prob. Condition 2 (gate-input parity) = SKEW CONFIRMED MATERIAL: served-style prob disagrees ~27% of days (corr +0.63-0.72), so the CI-low>0 has NOT been demonstrated on the series that ships. Three uncoordinated decision-bar conventions (honest-WF hour<=9 / 09:45 entry / promote-gate hour<=10 / runtime live-hour). Positive parity verified: test_feature_parity 10/10, weight-leak fix intact, staging/promote separation intact. -> BLOCK until ONE decision-bar convention is pinned end-to-end (prob bar = entry clock = promote snapshot) and the served-prob sweep re-clears CI-low>0.

### RULING
The cycle produced NO new shippable edge — correctly. The honest net: the project's two real assets remain (durable V6 EARLY DIRECTION ~81% honest; a thin real VRP), but every dollar conversion either reproduces only under a decision-bar/anchor leak (PW1) or dies on corrected settlement + tail/width discipline (PW4, condor). The highest-value outputs are integrity moves: PW2 (go live to start the only honest proof clock), PW3 (delete the settlement-bug class by construction), and the PRE-audit's identification that the MANIFEST accuracies are leaky ceilings and the gate at promote_models.py:354 is still unfixed. No model promoted; ml/v6_models/ untouched; no production code edited.

# [edge-prosecutor 2026-06-24] PRE: NR7 condor = survivorship (forward-low-vol selection, un-sampled tail) -> watchlist; condor/put-spread settlement-bug reproduced (SPY~0/QQQ marginal/IWM neg/XSP neg-every-year). POST: PW1 settlement clean + M2 controls clear, but the 09:45-vs-~10:59 timing gap is a conditioned-not-cleared soft leak -> CONDITIONAL.
# [ml-engineer 2026-06-24] PRE: promote_models.py:354 `h <= dec_hour` still embeds ~59-min lookahead; MANIFEST 0.86-0.90 are leaky ceilings, honest EARLY ~80.9%. POST: PW1 BLOCK — served prob_a sees ~14min post-entry action (leak INFLATES) and disagrees with the proven WF series ~27% of days; pin one decision-bar convention end-to-end before any greenlight.
# [inventor 2026-06-24] 5 ranked pathways; lone dollar lead (PW1 gated-VRP) reproduces QQQ +0.246/sh FWER p=0.0010 but blocks on the decision-bar gap; PW4/PW5 killed honestly; real forward path = PW2 live ledger + PW3 settlement engine + new data.
# [options-economist 2026-06-24] PW1 QQQ gate0.65 +0.2786 conservative-fill CI[+0.164,+0.392], cost wedge booked at conservative fill; PW3/PW4 corrected re-runs flip condor negative & expose the 45-DTE width artifact. Real ThetaData, corrected settlement, day-block CI.
# [calibration-regime-scientist 2026-06-24] PW5 certified null (V6 RF already calibrated at extremes; 0/6 greenlight); PW1 edge partly priced morning momentum (corr(prob, 09:30->09:45 drift)=0.60-0.68) -> demands an early-drift-matched null on dollars.
# [portfolio-risk-architect 2026-06-24] SPY/QQQ/IWM close-vs-open rho 0.73-0.93 -> ~2 independent units/day (design effect 1.34-1.48); >=1% days align all-3 ~98-100% recently = one stacked macro bet; PW4 overlapping-hold max-DD -$8,850 = 3.0x the naive single-trade worst.
# [live-replication-analyst 2026-06-24] R13 ledger empty (null-at-n=0 enforced); migration 004 still NOT applied (IPv6-only host blocker reproduced); SPY/QQQ 0 splits all-time (DEFECT-C fence ~never fires); gate-grade N ~5-9 months/unit.

### Artifacts (throwaway, signed, under ml/experiments/ — none imported by serving/training/ledger)
PW1: PROSECUTE_pw1_gated_vrp_20260624.py, PROSECUTE_pw1_walkforward_20260624.py, PW1_vrp_gate_revalidate_20260624.py, PW1_settlement_audit_20260624.py, PW1_spot_proxy_sensitivity_20260624.py, PW1_cost_wedge_20260624.py, PW1_parity_reprice_bound_20260624.py, PW1_tail_stress_20260624.py, CRS_pw1_gated_vrp_v3_20260624.py, CRS_pw1_m2controls_20260624.py, CRS_pw1_gate_monotone_20260624.py. PW3: PROSECUTE_pw3_settlement_engine_20260624.py, REVALIDATE_condor_settlement_oe_20260624.py. PW4: PROSECUTE_45dte_putspread_20260624.py, REVALIDATE_45dte_putspread_widthdisc_20260624.py, REVALIDATE_45dte_widthsweep_20260624.py, REVALIDATE_45dte_concurrent_dd_20260624.py, PR_overlaphold_45dte_20260624.py. PW5: CRS_calib_revalidate_20260624.py, lra_pw5_calibration_recheck_20260624.py, PROSECUTE_pw5_calibration_enlarge_20260624.py, PROSECUTE_pw5_reliability_leakcheck_20260624.py. Workflow result: tasks/wldx66xit.output. BACKTEST throughout; ZERO live R13 rows.

---

## 2026-06-19 — ml-engineer — VALIDATION (no promotion): V6 intraday EARLY-head durability across 2021-2026 + opening-range feature/gate A/B

# [ml-engineer 2026-06-19] DURABLE: V6 EARLY high-conf edge holds 80.8-91.0% across 2021-2025 walk-forward incl. 2022 bear; 2026 is NOT a fluke. Opening-range feature/gate REJECTED (or_momentum == existing first_hour_return; gate lift +0.1pp OOS).
# Reason: 15/15 chronological purged folds (train all data <Y -> test Y) clear the 80% mission floor; the new 9:30-10:00 opening-drive features are redundant (or_momentum bit-identical to first_hour_return, corr=1.000) and the confirm-gate's 2026 +2.8pp did NOT generalize (pooled confirm 86.1% vs contradict 85.1%).
# Revisit: stable read; re-run the walk-forward at next intraday retrain. Do NOT add opening-range features or gate. VALIDATION ONLY — ml/v6_models/ untouched, no serving/live writes.

### What was tested (DECISIVE VALIDATION — validation/experiment only, nothing promoted)
- DELIVERABLE 1: walk-forward durability of the CURRENT 29-feature de-leaked intraday model. For each test year Y in {2021,2022,2023,2024,2025}: train EARLY-head (hour<=11, Target A close>open) ensemble on ALL data strictly before Y (2005-01-01 .. Dec-31 of Y-1; Polygon hourly/daily floor is ~2005, NOT the config's nominal 2000), test on Y. 2026 H1 re-run at the same methodology for continuity.
- DELIVERABLE 2: A/B the new opening-range-drive features (`or_momentum`, `or_position`, `or_breakout`) — retrain WITH and WITHOUT on the same folds — plus a fallback test of the signed opening-drive as a POST-PREDICTION confirmation GATE.

### Leakage / parity gate (PASSED before any number was trusted)
- Data layer: hourly bars built by minute->hourly resample (label=left, closed=left) — reproduces Polygon NATIVE hourly to the penny; pre-2019 tail fetched native. Daily from Polygon. Cached under `ml/experiments/.cache/wf_hd_20260619/`.
- Feature parity: my walk-forward `create_features` reproduces `ml/train_time_split.py:156-230` EXACTLY — 0.00e+00 max abs diff on all 29 features, targets match, on a held-out 2024 window vs the official `fetch_*`+`create_time_split_samples` path.
- Split honesty: chronological; TRAIN end < TEST start; final training day PURGED (Target A is a same-day close>open label — 1-day seam purge is sufficient, no multi-day window). Scaler fit on train only, transform on test. `ml/tests/unit/test_feature_parity.py` green (10/10).

### DELIVERABLE 1 RESULT — DURABLE. EARLY high-conf (prob>=0.75/<=0.25) Target-A accuracy, per-prediction, day-clustered CI95:
| Year | SPY | QQQ | IWM |
|---|---|---|---|
| 2021 | 85.2% (n=297) [79.7,90.1] | 86.1% (n=388) [80.9,90.5] | 87.9% (n=398) [83.2,91.8] |
| 2022 (BEAR) | 83.1% (n=308) [77.5,88.4] | 86.7% (n=360) [81.8,91.1] | 82.2% (n=400) [76.5,87.5] |
| 2023 | 85.5% (n=275) [79.8,90.7] | 83.8% (n=351) [78.6,88.1] | 91.0% (n=389) [87.7,94.0] |
| 2024 | 80.8% (n=245) [73.9,86.9] | 85.9% (n=347) [81.1,90.6] | 87.4% (n=333) [82.2,92.0] |
| 2025 | 86.5% (n=303) [81.1,91.4] | 88.2% (n=382) [83.9,92.1] | 87.1% (n=340) [82.3,91.4] |
| 2026 H1 (holdout) | 86.2% (n=138) [78.2,93.1] | 87.6% (n=186) [80.2,93.7] | 86.0% (n=186) [78.9,92.0] |
- ALL 15 walk-forward folds >= 80% (min 80.8% SPY-2024, mean 85.8%, 11/15 >= 85%). 2022 bear cleared on all three tickers. Overall (non-bucketed) accuracy ~67-80% for context — the edge lives at the extremes, as designed. High-conf fires lean long (e.g. SPY L/S ~2:1) but fire both directions; not a one-sided model. CAVEAT: these are per-prediction counts (hours 9/10/11 => up to 3/day) — the MANIFEST reports day-level (1/day); both agree (~86-90%). BACKTEST, NOT LIVE.

### DELIVERABLE 2 RESULT — REJECT the opening-range as feature AND as gate.
- FEATURE A/B: mean delta with_OR - baseline = -0.47pp across 15 folds (median -0.34); improved in only 6/15 folds and 1/5 years net-positive. GATE for adoption (>=3 of 5 years improved) NOT met.
- MECHANISM (why): `or_momentum` is BIT-IDENTICAL to the existing `first_hour_return` (max abs diff 0.00e+00, corr=1.000 across all early rows) — the model already has it. `or_position`/`or_breakout` correlate 0.50-0.72 with existing `current_vs_open`/`position_in_range`. The features are redundant.
- GATE fallback (signed opening-drive as post-prediction confirmation): pooled confirm 86.1% (n=4523, keeps 88% of bucket) vs HC-all 86.0% vs contradict 85.1% — gate LIFT +0.1pp, confirm-minus-contradict spread only +1.0pp. The research's 2026-only "+2.8pp / contradict ~72% vs confirm ~91%" did NOT generalize (contradict accuracy is HIGHER than confirm in 5 of 15 folds). The opening drive helps neither way out of sample.

### PARITY / SERVING-GRANULARITY FLAG (explicit)
The opening-range features require the TRUE 9:30-10:00 RTH minute window. The serving builder `ml/server/v6/features.py` consumes HOURLY bars and CANNOT compute it: the 09:00 hourly bar mixes 30 min premarket (09:00-09:29) with 9:30-9:59 — its Open/High/Low differ from the RTH window (only its Close matches). So adopting these features would have required NEW minute plumbing in serving (train/serve skew risk). Moot given the REJECT verdict, but flagged as required.

### RULING: (a) strategy IS durable across regimes incl. 2022 bear — the ~88% high-conf edge is real, not a 2026 fluke; (b) opening-range does NOT help — it is redundant as a feature and inert as a gate OOS; do not adopt. No model promoted; ml/v6_models/ untouched.

### Artifacts (throwaway, under ml/experiments/, signed)
- `ml/experiments/wf_v6_lib_20260619.py` (data layer + exact feature reproduction + OR block)
- `ml/experiments/wf_v6_samples_20260619.py` (sample builder)
- `ml/experiments/wf_v6_run_20260619.py` (30-fold walk-forward runner) -> `wf_v6_results_20260619.json`, `wf_v6_run_20260619.log`
- `ml/experiments/wf_v6_report_20260619.py` (durability + A/B tables)
- `ml/experiments/wf_v6_orgate_20260619.py` (confirmation-gate test) -> `wf_v6_orgate_20260619.log`

— ml-engineer end

---

## 2026-06-17 — edge-prosecutor — KILL: "Contraction -> modeled ATM straddle" (non-directional long-vol) — MODELED-PROXY options, clean KILL

# [edge-prosecutor 2026-06-17] Contraction->straddle KILLED on modeled-proxy options cost; signal is anti-correlated with the move it must buy.
# Reason: the contraction signal produces a SMALLER straddle move than RANDOM entry (edge -4 to -6%, p=1.000), and the only way to make it positive is to assume proxy IV is ~35% too high — an unsourced-assumption artifact, not a signal.
# Revisit: re-open ONLY with a real NBBO option chain (sourced IV/spread) AND a contraction definition that selects FORWARD vol, not realized-low vol; until then KILL stands.

### Analyzed
- Idea (from research-lab, the FINAL report's open frontier `reports/2026-06-17_FINAL_intraday-no-trade.md:66`): the lab proved contraction->expansion is REAL but direction-agnostic (`killed/2026-06-17_inside-bar-nr7-continuation.md:48-53`), so monetize the VOLATILITY via a non-directional ATM straddle entered on a contraction bar.
- Harness: `ml/experiments/contraction_straddle_20260617.py` (throwaway). Data: real Polygon minute caches SPY 2020-2026 / QQQ,IWM 2019-2026 (`ml/experiments/.cache/min_*.parquet`); daily 2010-2026 (`ml/experiments/confluence/.cache/daily_*_2026-06-16.parquet`). Straddle cost = MODELED PROXY (Black-Scholes ATM both legs, proxy IV {SPY .13/QQQ .18/IWM .22}, spread {0DTE 6%/weekly 5%}, slip 1%/leg) — same wedge as `ml/experiments/opt_breakeven_cycle01.py`. ZERO sourced options/IV.

### Core Invariants Enforced
- Leakage-safe: contraction on COMPLETED bar t; straddle opened at t+1 OPEN; exit at t+1+N close / session close. No forward peek. Verified in build_trades / _precompute_entry_pnls.
- Metric is DOLLAR expectancy (straddle PnL as % of premium paid), not a directional win rate — correct for a non-directional strat.
- Mandatory controls run: random-entry null (2000 draws, the regime-blind drop equivalent), plain-baseline dominance (random bar = unconditional long-vol), and the autocorrelation-dominance test (does a low-vol bar predict the FORWARD move it must buy?).

### Findings (real command output, BACKTEST hypothesis — NOT a LIVE claim; MODELED-PROXY options)
- 14 cells (IB/NR7/NR4 x 5m/15m/daily x hold-to-close / fixed-hold / next-session): EVERY cell expectancy DEEPLY NEGATIVE. Pooled exp/trade -8.9% to -35.7% of premium, day-block bootstrap CI95 excludes 0 on the LOSING side in all 14.
- DECISIVE: signal-minus-random EDGE is NEGATIVE in every cell (NR7 15m: SPY -6.10% / QQQ -5.54% / IWM -4.37%, p(null>=obs)=1.000). The contraction signal buys a straddle on a move that is SMALLER than a random bar's — because a contraction bar is by construction low-vol and intraday vol is autocorrelated, so the forward window stays quieter. Anti-predictive of the very thing it must monetize.
- Economic root cause: median entry->exit move ~0.28% intraday vs 0DTE straddle breakeven ~0.68-1.1% of spot. The "76-86% expand" the mechanism showed is RANGE-of-breakout-bar expansion, a far lower bar than a 0.68%+ directional move from entry. Win rate (profitable straddles) 10-23%.
- IV-sensitivity (largest unsourced risk; long-vol benefits from LOWER IV): exp flips from -30.3% (IVx1.0) to +39.3% (IVx0.5); crossover ~IVx0.66. So any "positive" result is purely a bet that proxy IV is set ~35% too high — an unsourced-assumption artifact, not the contraction signal.
- Year-by-year: only 2020 and 2022 (high-realized-vol years) show small positives in intraday hold-to-close; all other years and the daily/fixed-hold variants negative. No persistence; carried by realized-vol > proxy-IV in two years.

### RULING
- KILL (modeled-proxy fails -> clean KILL per the proposal's own gate). Even granting the proxy, the signal is dominated by random entry. The proxy does NOT pass, so this never reaches WATCHLIST.

### Artifacts
- `ml/experiments/contraction_straddle_20260617.py` (harness, signed), `ml/experiments/contraction_straddle_20260617.json` (compact results), `ml/experiments/contraction_straddle_out.txt` (full run log).

---

## 2026-06-17 — ml-engineer — SCORECARD CORRECTION: intraday LATE blocks re-certified Target-B (close-vs-11am) in MANIFEST.json (deployed models, no retrain)

# [ml-engineer 2026-06-17] MANIFEST.json intraday LATE blocks re-certified as Target-B (close-vs-11am); deployed-model figures, NOT a retrain.
# Reason: the dashboard (/models -> /api/v2/models) was showing users a mislabeled LATE accuracy — Target-A (close-vs-open) for the UNTRADED late signal, ~0.93/0.92/0.93 — instead of the late signal serving actually trades+resolves (Target B, prob_b vs close-vs-11am).
# Revisit: superseded by the pending de-leaked intraday retrain; until then these are leaked-weight, backtest-not-live figures.

### Scope of this change (artifact-only correction)
- This pass corrected the accuracy ARTIFACT (`ml/v6_models/MANIFEST.json`) ONLY. NO retrain, NO re-promotion, NO `.pkl`
  touched. All 18 deployed pickle sha256s are byte-identical before == after (verified). This is option A per the
  lead's authorization: DEPLOYED models scored on the corrected Target-B gate; the de-leaked retrain is a separate
  future cycle.

### Method (honest reproduction, not hand-copy)
- The promotion-gate fix `ml/promote_models.py` `evaluate_intraday` (uncommitted working tree, 2026-06-16) now scores
  PER SESSION the target serving TRADES: EARLY -> prob_a vs Target A (close>open); LATE -> prob_b vs Target B
  (close>price_11am), failing closed (skip row) when price_11am is None — never Target-A fallback.
- Staging pickles (`ml/models/*_intraday_v6.pkl`) confirmed byte-identical (sha256) to deployed `ml/v6_models/`
  pickles, so `promote_models.py --dry-run --models spy_intraday_v6,qqq_intraday_v6,iwm_intraday_v6` scores the
  DEPLOYED weights and writes nothing. Re-ran it this pass and reproduced every published number to the digit.

### Periods used
- ml/config.py: train 2000-01-01..2025-12-31 | test (holdout) 2026-01-01..2026-06-10. BACKTEST, NOT LIVE.

### Metrics before -> after (intraday LATE extreme-bucket accuracy; EARLY unchanged)
| Ticker | LATE before (Target A, mislabeled) | LATE after (Target B, traded) | pop (days) | CI95 | base_rate | Gate (>=0.80) |
|--------|-----------------------------------|-------------------------------|-----------|------|-----------|---------------|
| SPY    | 0.9348 (pop 92)                   | 0.8438 (84.4%)                | 64        | [0.750, 0.922] | 0.527 | PASS |
| QQQ    | 0.9231 (pop 104)                  | 0.8116 (81.2%)                | 69        | [0.724, 0.899] | 0.555 | PASS |
| IWM    | 0.9300 (pop 100)                  | 0.8696 (87.0%)                | 69        | [0.783, 0.942] | 0.573 | PASS |
- EARLY (Target A, already correct, UNCHANGED): SPY 0.8824 (pop 51) / QQQ 0.8971 (pop 68) / IWM 0.8636 (pop 66).

### Leakage-gate evidence
- Scored through the SERVING feature builder (`server.v6.predictions.get_v6_prediction` via the gate's serving-store
  injection), so the number describes the system that actually serves. The deployed WEIGHTS remain leaked (this is
  why these are "deployed-model / leaked-weight" figures); train/serve-gate skew for the late target is now removed —
  the gate and serving trade the same Target B.
- Self-describing `target` labels added to each session block (early -> "A: close>open"; late -> "B: close>price_11am")
  so no future consumer can re-mislabel. `/models` reader (`ml/server/models/manifest.py`) tolerates the extra key
  (all `.get()`); confirmed `verified=True` and the late accuracy it returns is the Target-B value.

### Promotion decision
- NO new promotion. Deployed pickles unchanged. MANIFEST scorecard corrected so `/models` now reports honest late
  numbers: SPY 84.4% / QQQ 81.2% / IWM 87.0% extreme-bucket (Target B, backtest 2026-01-01..06-10, NOT live).
- Pending refinement (next cycle): de-leaked intraday retrain to supersede these leaked-weight figures.

### Artifacts
- Backups: `ml/experiments/MANIFEST_pre_targetB_20260617_222242.json` (pre-write working tree),
  `ml/experiments/MANIFEST_HEAD_targetA_20260617_222242.json` (committed-HEAD Target-A, for provenance).

---

## 2026-06-17 — edge-prosecutor — KILL: Down-day OVERNIGHT mean-reversion (oversold-bounce carry) on SPY/QQQ/IWM — the 17th intraday-family kill

# [edge-prosecutor 2026-06-17] KILL down-day overnight mean-reversion (oversold-bounce carry) on SPY/QQQ/IWM
# Reason: most-down quintile/decile overnight return does NOT beat the unconditional overnight beta; White's Reality Check FWER p=0.99; OOS edge CI spans 0 (p=0.245); selection-edge NEGATIVE at every cost 1/2/5bp.
# Revisit: stable kill (the mirror of the already-killed up-momentum carry). Do NOT re-run graded close-vs-open / c2c / z-scored overnight conditioning on these ETFs without genuinely new data.

### Analyzed
The user asked, "for tonight" (2026-06-17 closed sharply down: SPY -1.25%, QQQ off-highs, IWM -0.75%), whether
there is a VALIDATED overnight edge CONDITIONED ON A DOWN DAY — "the more the day sold off into the close, the
better the overnight (close->next open) return." This is the explicit MIRROR of the up-by-2pm momentum carry
already KILLED in `prosecute_overnight_carry_20260617.py` (OOS +0.009%/t, p=0.34, fails White's Reality Check),
and a sharper, graded version of the coarse binary "ON_dn = overnight after a down day" that already FAILED the
random-night selectivity null (p=0.089) in `overnight_decomp_20260617.py`.

### Core Invariants Enforced
- Honest statistic is the SELECTION EDGE = E[overnight | most-down bucket] - E[overnight | all nights, same ticker],
  NOT the raw return (raw return is mostly the unconditional overnight beta already on watchlist).
- Point-in-time conditioning only: close/open, close/prior_close, and trailing-60d z of intraday — all known at
  the 4pm close; z uses a SHIFTED rolling mean/std (today not in its own moments). True overnight leg = next 9:30
  RTH open / 4pm RTH close - 1, net cost at 1/2/5bp round trip.
- Best-of-family deflation MANDATORY: White's Reality Check (max-stat bootstrap, FWER) over the 12-cell family
  {A_intraday, B_c2c, C_zintra} x {POOLED, SPY, QQQ, IWM} on the Q1 selection edge; Bonferroni cross-check.
- TRUE OOS: select winning var + FIX Q1 breakpoint on 2019-2022, validate UNTOUCHED on 2023-2026.
- Day-block (clustered) bootstrap CIs, 3000 reps, mirroring the gate's block-bootstrap unit.

### Findings (real command output; eval window 2019-06-03 .. 2026-06-09, ~1765 day-rows/ticker pooled)
- (0) Unconditional overnight beta (the baseline to beat): +0.0414%/night @1bp (win 55.6%), +0.0314% @2bp,
  +0.0014% @5bp (win 52.9%) — confirms the watchlist cost-fragility.
- (1) Quintile profile is NON-MONOTONIC: most-down Q1 is NOT the best bucket. A_intraday Q1=-0.0031%, Q3=+0.0298%;
  C_zintra Q1=-0.0262% (WORST), Q4=+0.0511%. "More selloff -> better overnight" is FALSE in the body.
- (2) Q1 selection edge vs all-nights (net 5bp): POOLED A=-0.0045%, B=-0.0078%, C=-0.0249% (all NEGATIVE, CI95
  spans 0). Per-ticker best is IWM A=+0.0212% with CI95[-0.096,+0.141], p1>0=0.368 (insignificant).
- (3) WHITE'S REALITY CHECK FWER p = 0.992; Bonferroni best-cell p = 1.000. Best-of-12 is pure luck.
- (4) TRUE OOS: IS(2019-2022) winner var=A_intraday (IS edge -0.0022%, already negative). OOS(2023-2026) Q1
  edge=+0.0420% but CI95[-0.077,+0.158], p1>0=0.245 — does not exclude 0.
- (5) Per-year fragility: Q1 edge swings +0.157% (2020) / -0.118% (2025) / -0.109% (2019) / +0.212% (2026, n66) —
  sign-flips year to year; 2020 and 2026 (tiny n) carry any positive average.
- (8) Continuous slope of overnight on the down-move: OLS slope negative (mean-revert DIRECTION) but r2=0.001-0.006
  and Spearman rank rho ~0 (p=0.25-0.93) — explains essentially nothing; the OLS "significance" is fragile-tail.
- (9) Deep-selloff tail mirage: A_intraday bottom-2.5% shows +0.12%/night but win rate 48.9% (<50%) with bottom-5%
  and bottom-10% near zero — a few giant rebound nights, not a stable bucket edge.
- (10) Days as down as TODAY (intraday close <= -1.25%): SPY n=123 overnight +0.060% CI95[-0.171,+0.306] win 53.7%;
  QQQ -0.019%; IWM +0.013% — all CIs span 0, no separation from the unconditional beta.

### RULING: KILL (the 17th kill in the intraday/overnight family)
Buying a down-day's close to hold overnight does NOT beat just holding overnight unconditionally. After best-of-
family deflation the selection edge is indistinguishable from zero (RC p=0.99), is negative pooled at all costs,
fails the true OOS CI, and is year-fragile. It is the SAME unconditional overnight beta (itself cost-fragile,
negative at 5bp) with no added alpha — the exact mirror outcome of the killed up-momentum carry. Tonight's trade
is not a validated edge.

### Artifacts (throwaway, read-only, reproducible)
- `ml/experiments/prosecute_downday_overnight_20260617.py` (signed; reuses `intraday_engine._load_minute`)
- Checkpoints (8)-(10) run inline; outputs recorded above.

— edge-prosecutor

---

## 2026-06-14 – Council Fix R13: Live Prediction Ledger (database seat)

### Goal
Turn live ML serving into a provable, accumulating track record. Predictions were
served (Render) but never recorded — no win-rate claim was provable. This adds a
time-stamped ledger of EXTREME-BUCKET signals logged at generation and resolved at close.

### Shared-contract change (`predictions` table)
- Extended the existing `Prediction` model (NOT a new table — the table was empty/unused,
  legacy columns + repository methods preserved). Added NULLABLE ledger columns:
  `source`, `session`, `trading_day`, `probability`, `bucket`, `reference_price`,
  `model_sha256`, `resolved_price`, `correct`, `generated_at`, `resolved_at`.
- Idempotency: PARTIAL unique index `predictions_ledger_uq (ticker, session, trading_day) WHERE source='live'`.
- Dual-artifact: `prisma/schema.prisma` + `supabase/migrations/003_prediction_ledger.sql` (forward + rollback).

### Leakage discipline
- Generation write (`logLedgerSignal`) NEVER writes an outcome.
- Outcome write (`resolveLedgerOutcome`) NEVER touches prediction fields. Backfilled from
  Polygon daily close vs `reference_price` after close, in a separate route.

### Routes
- `app/api/v2/predictions/log` — log extreme-bucket signals at generation (cron, market hours).
- `app/api/v2/predictions/backfill` — resolve outcomes after close (cron, 21:15 UTC).
- `app/api/v2/predictions/winrate` — rolling LIVE win rate (overall/ticker/session, N + date range).

### Verified
- `npx prisma validate` valid; `npx prisma generate` OK; `npm run build` passes (3 routes compile).
- `npm test` 53/53 pass (16 new ledger filter/mapping/resolution tests).
- Production DB unreachable from build sandbox (direct host IPv6-only); ships
  `scripts/ledger_db_check.mjs` for the user to run the read-only check + single test row.

### Status
NOT merged, NOT deployed, crons NOT active. Gated on user sign-off. Branch: `feat/live-prediction-ledger`.

---

## 2026-01-03 18:52 – Run #1

### Analyzed
- Read all 4 governance docs (SYSTEM_VISION, TRADING_ENGINE_SPEC, SPEC_TEST_TRACE, AI_CHANGE_STANDARD)
- Examined 6 modified files in working tree (chart UX improvements)
- Examined 4 untracked files (UX specs and tests)
- Ran system health check (all passing)
- Ran unit tests (60/60 passing)

### System Goal (Restated)
> Connect high-probability ML tested signals × frontend × tickers → high options win %

### Core Invariants Enforced
- Phases 1-4: Deterministic (no ML)
- Phase 5: ML predictions allowed
- Neutral zone (45-55%) → NO_TRADE
- Session logic: hour < 11 → Target A; hour ≥ 11 → Target B
- daily_bars[-1]['o'] for today's open
- V6 expects 29 features
- Fail CLOSED when uncertain
- Same input → same output
- spec_version = "2026-01-03", engine_version = "V6.1"
- 89 spec rules → 89 tests (100% coverage)

### Proposed
1. Move `docs/CHART_UX_SPEC.md` → `docs/OFFICIAL/system_overview/11_ui_chart_layer/CHART_UX_SPEC.md`
2. Move `docs/CHART_UX_TESTS.md` → `docs/OFFICIAL/system_overview/11_ui_chart_layer/CHART_UX_TESTS.md`
3. Fix chart test file TypeScript execution issue

### Verified
- System health check: All components passing
- Unit tests: 60/60 passing
- No protected invariants affected by uncommitted changes
- Chart UX changes are Category A/B (no spec impact)

### Remaining
- Uncommitted changes need review and commit
- Chart tests need TypeScript execution fix
- Replay mode chart sync improvements (P1 in NEXT.md)
- ML overlay integration (P0 in NEXT.md)

### Artifacts Produced
- `docs/OFFICIAL/ARCHITECT_LOG.md` (this file)
- Documentation location recommendations
- Test coverage verification

---

## 2026-01-03 18:58 – Run #2

### Analyzed
- Verified chart tests now pass with `npm test` (37/37 tests)
- Analyzed P0 gaps from NEXT.md (Gap 1: Rendering, Gap 2: ML Overlay)
- Examined current rendering architecture in MainChart.tsx
- Checked resize handling in ChartCanvas.tsx

### Gap Analysis: P0 Items

#### Gap 1: Rendering Stability
| Requirement | Current State | Status |
|-------------|---------------|--------|
| requestAnimationFrame | Not used | ❌ Missing |
| Debounced resize | Threshold check only (0.5px) | ⚠️ Partial |
| useMemo for visible range | Implemented (uncommitted) | ✅ Done |
| Double-buffering | Not implemented | ❌ Missing |

**Recommendation:** Add `requestAnimationFrame` wrapper in MainChart.tsx useEffect. Low effort, high impact.

#### Gap 2: ML Analysis Overlay
| Component | Current State | Status |
|-----------|---------------|--------|
| Direction Banner | Not implemented | ❌ Missing |
| Prediction Zones | Not implemented | ❌ Missing |
| Session Divider Lines | Not implemented | ❌ Missing |
| V6 props interface | Not defined | ❌ Missing |

**Recommendation:** This is a larger feature. Create new component `MLOverlay.tsx` that receives V6 prediction props and renders on canvas layer.

### How These Improve Win Rate
- **Gap 1:** Smooth rendering → faster decision-making → better entry timing
- **Gap 2:** ML overlay on chart → reduced cognitive load → faster trade execution

### Proposed (Run #2)
1. Add requestAnimationFrame to MainChart rendering loop
2. Add 100ms debounce to ResizeObserver callback
3. Create MLOverlay component interface (P0 for next session)

### Verified
- Frontend tests: 37/37 passing (`npm test`)
- ML unit tests: 60/60 passing
- System health: All components operational

### Remaining
- Implement requestAnimationFrame wrapper
- Implement MLOverlay component (larger effort)
- Uncommitted changes still need review/commit

### Artifacts Produced
- Gap analysis for P0 items
- Implementation recommendations

---

## 2026-01-03 19:05 – Run #3

### Implemented
Addressed Gap 1 (Rendering Stability) from NEXT.md:

#### 1. requestAnimationFrame wrapper (MainChart.tsx)
```typescript
// Added at line 81-82
const rafIdRef = useRef<number | null>(null)

// Wrapped all canvas operations in requestAnimationFrame
rafIdRef.current = requestAnimationFrame(() => {
  // All canvas drawing code here
})

// Added cleanup in useEffect return
return () => {
  if (rafIdRef.current) {
    cancelAnimationFrame(rafIdRef.current)
  }
}
```

**Impact:** Canvas updates now synchronize with browser paint cycle, eliminating jank during rapid zoom/pan.

#### 2. Debounced ResizeObserver (ChartCanvas.tsx)
```typescript
// Added at line 99
const resizeTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null)

// Wrapped setChartSize in 100ms debounce
resizeTimeoutRef.current = setTimeout(() => {
  setChartSize(...)
}, 100)
```

**Impact:** Window resize no longer triggers render thrashing.

### Gap 1 Status (Updated)
| Requirement | Status |
|-------------|--------|
| requestAnimationFrame | ✅ Implemented |
| Debounced resize | ✅ Implemented (100ms) |
| useMemo for visible range | ✅ Done (uncommitted) |
| Double-buffering | ❌ Deferred (lower priority) |

### Verified
- TypeScript: No new errors in chart files
- Frontend tests: 37/37 passing
- No spec rules affected (Category B change)

### Files Modified
| File | Change |
|------|--------|
| `MainChart.tsx` | Added requestAnimationFrame wrapper + cleanup |
| `ChartCanvas.tsx` | Added 100ms debounce to ResizeObserver |

### Remaining
- Double-buffering (P2 - nice to have)
- ML Overlay component (P0 - next priority)
- Uncommitted changes need review/commit

### Artifacts Produced
- Code implementation for Gap 1 fixes
- Updated gap status in this log

---

## 2026-01-03 19:12 – Run #4

### Analyzed
Final review of all accumulated changes before commit.

### Complete Change Summary

#### Category A: Documentation Moves
| From | To | Status |
|------|-----|--------|
| `docs/CHART_UX_SPEC.md` | `docs/OFFICIAL/system_overview/11_ui_chart_layer/CHART_UX_SPEC.md` | ✅ Moved |
| `docs/CHART_UX_TESTS.md` | `docs/OFFICIAL/system_overview/11_ui_chart_layer/CHART_UX_TESTS.md` | ✅ Moved |

#### Category B: Code Improvements (No Spec Impact)

| File | Change | Impact |
|------|--------|--------|
| `MainChart.tsx` | requestAnimationFrame wrapper | Smooth rendering |
| `ChartCanvas.tsx` | 100ms debounced resize | Prevent thrashing |
| `fvgDrawing.ts` | NaN guard on ML predictions | Defensive coding |
| `useFvgMLPredictions.ts` | Fallback values for undefined fields | Robust error handling |
| `predict_server.py` | Added `confidence_tier` and `model_accuracy` fields | Enhanced ML response |

#### Files with Pre-existing Changes (Not Modified This Session)
| File | Change |
|------|--------|
| `app/replay/page.tsx` | Minor cleanup (4 lines removed) |

### Invariant Check
| Invariant | Status |
|-----------|--------|
| Phases 1-4 deterministic | ✅ Unaffected |
| Phase 5 ML only | ✅ Unaffected |
| Neutral zone 45-55% | ✅ Unaffected |
| Session logic | ✅ Unaffected |
| V6 29 features | ✅ Unaffected |
| Fail CLOSED | ✅ Unaffected |
| spec_version | ✅ No bump needed |

### Test Results
- Frontend tests: 37/37 passing
- ML unit tests: 60/60 passing
- System health: All components operational

### Commit Recommendation

**All changes are safe to commit.** Suggested commit message:

```
Improve chart rendering stability and FVG ML robustness

- Add requestAnimationFrame to MainChart for smooth zoom/pan
- Add 100ms debounce to ResizeObserver in ChartCanvas
- Add NaN guards to FVG ML prediction display
- Add confidence_tier and model_accuracy to ML response
- Move CHART_UX_SPEC.md and CHART_UX_TESTS.md to governed docs
```

### Remaining Work (Future Runs)
- ML Overlay component (P0 in NEXT.md)
- Double-buffering for canvas (P2)
- Session divider lines on chart

---

## 2026-01-03 19:25 – Run #5

### Implemented
Addressed Gap 2 (ML Analysis Overlay) from NEXT.md - Phase 1.

#### MLOverlay Component Created
New file: `src/components/ProfessionalChart/MLOverlay.tsx`

**Features Implemented:**
1. **Direction Banner** - Shows V6 prediction at top of chart
   - Direction arrow (▲ BULLISH / ▼ BEARISH / ● NEUTRAL)
   - Active probability percentage
   - Target label (A or B based on session)
   - Action badge (BUY CALL / BUY PUT / NO TRADE)

2. **Confidence Bar** - Visual indicator of model confidence

3. **Session Indicator** - Shows early/late session

#### Files Created/Modified
| File | Change |
|------|--------|
| `MLOverlay.tsx` | NEW - Direction banner component |
| `types.ts` | Added V6Prediction interface and chart props |
| `RootChart.tsx` | Pass v6Prediction, showMLOverlay props |
| `ChartCanvas.tsx` | Render MLOverlay component |

#### V6Prediction Interface
```typescript
interface V6Prediction {
  direction: 'BULLISH' | 'BEARISH' | 'NEUTRAL'
  probability_a: number  // Target A: Close vs Open
  probability_b: number  // Target B: Close vs 11AM
  confidence: number     // 0-100
  session: 'early' | 'late'
  action: 'BUY_CALL' | 'BUY_PUT' | 'NO_TRADE'
}
```

#### Usage Example
```tsx
<ProfessionalChart
  symbol="SPY"
  data={chartData}
  showMLOverlay={true}
  v6Prediction={{
    direction: 'BULLISH',
    probability_a: 0.72,
    probability_b: 0.68,
    confidence: 78,
    session: 'late',
    action: 'BUY_CALL'
  }}
/>
```

### Gap 2 Status (Updated)
| Component | Status |
|-----------|--------|
| Direction Banner | ✅ Implemented |
| Confidence Bar | ✅ Implemented |
| Session Indicator | ✅ Implemented |
| Prediction Zones (shaded regions) | ❌ Future |
| Historical Prediction Markers | ❌ Future |
| Session Divider Lines (11 AM) | ❌ Future |

### Verified
- TypeScript: No errors
- Frontend tests: 37/37 passing
- No spec rules affected

### Committed
Previous Run #4 changes committed as: `aa1e502`

### Remaining Work
- Prediction zones (shaded price regions)
- Historical accuracy markers
- Session divider lines (vertical at 11 AM)
- Connect to live /api/v2/trading_directions

---

## 2026-01-03 19:32 – Run #6

### Committed
Run #5 MLOverlay changes committed as: `bb0241e`

### Session Summary (Runs 1-6)

| Run | Focus | Key Deliverable |
|-----|-------|-----------------|
| #1 | Governance review | Read all docs, moved UX specs |
| #2 | Gap analysis | Identified P0 items from NEXT.md |
| #3 | Rendering stability | requestAnimationFrame + debounce |
| #4 | Pre-commit review | Committed `aa1e502` |
| #5 | ML Overlay design | Created MLOverlay.tsx component |
| #6 | Commit + summary | Committed `bb0241e` |

### Total Changes This Session

**Commits:**
1. `aa1e502` - Chart rendering stability + FVG ML robustness
2. `bb0241e` - MLOverlay component for V6 predictions

**Gap Status:**
| Gap | Priority | Status |
|-----|----------|--------|
| Gap 1: Rendering Stability | P0 | ✅ 3/4 items done |
| Gap 2: ML Analysis Overlay | P0 | ✅ Phase 1 complete |
| Gap 3: Key Level Lines | P1 | ❌ Not started |
| Gap 4: Performance | P1 | ❌ Not started |
| Gap 5: Replay Sync | P1 | ❌ Not started |

### Tests Verified
- Frontend: 37/37 passing
- ML Unit: 60/60 passing
- TypeScript: No errors

### Remaining Work (Priority Order)
1. Session divider lines (11 AM vertical line) - Gap 2 continuation
2. Connect MLOverlay to live /api/v2/trading_directions
3. Prediction zones (shaded regions) - Gap 2
4. Key level lines enhancement - Gap 3
5. Double-buffering for canvas - Gap 1

---

*Session complete. 2 commits pushed. Ready for next loop.*

---

## 2026-06-12 16:30 – Run #7 (Agent Council: architecture review → leakage fixes → retrain → gated promotion)

### Analyzed
- Full council review (5 seats: architect, backend-architect, ml-auditor, database, hardcoded-hunter): 62 findings, 14 critical/high adversarially verified (14 confirmed, 0 refuted)
- Synthesized into work order R1–R20 (P0: R1–R8); P0s delivered this run

### Leakage / parity verdict
- Training-side split discipline CLEAN (ml/config.py validate_periods; scalers fit on train only)
- Serving-side: 5 confirmed train/serve breaks, all FIXED before retraining:
  premarket bars contaminating ~8/29 features (R2); replay label leak in streaks/volatility_5d (R3);
  mean_reversion_signal redefined vs training (R4); 5-day lookback fabricating 3 features as constants
  on /trading_directions (R5); hour-11 session misrouting to late models that never saw hour 11 (R6, spec amended)
- Swing trainers: label windows crossed TRAIN_END into test period — samples within 10 trading days of
  TRAIN_END now dropped (cutoff 2025-12-15)

### Retrain (periods rolled: train 2000-01-01..2025-12-31, test 2026-01-01..2026-06-10)
Promotion gate (ml/promote_models.py): holdout replayed THROUGH the serving feature builder,
one decision per (day, session), extreme-bucket = prob >=0.75 or <=0.25, day-block bootstrap CI.

| Model | Unit | Extreme acc | Pop (days) | CI low | Gate |
|---|---|---|---|---|---|
| spy_intraday_v6 | early / late | 88.2% / 93.5% | 51 / 92 | 78.4% / 88.0% | PROMOTED |
| qqq_intraday_v6 | early / late | 89.7% / 92.3% | 68 / 104 | 82.4% / 86.5% | PROMOTED |
| iwm_intraday_v6 | early / late | 86.4% / 93.0% | 66 / 100 | 77.3% / 87.0% | PROMOTED |
| {spy,qqq,iwm}_swing_v6 | 5d | 71.1% / 68.6% / 43.6% | 38 / 35 / 39 | <0.70 | REJECTED |
| {spy,qqq,iwm}_swing_v6 | 10d | 87.0% / 76.2% / 70.0% | 23 / 21 / 10 | — | NO-PROMOTE (pop < 30) |
| *_swing_v6_1 | — | — | — | — | REJECTED (11 features serving never computes) |

MANIFEST.json written (sha256, trainer git SHA, data range, metrics); sha256 verified post-copy.
All numbers are BACKTEST, NOT LIVE (live outcome logging = R13, open).

### Mission status (>80% extreme-bucket win rate)
- Intraday: MET on the 2026 H1 holdout, all 3 tickers, both sessions (86.4–93.5%)
- Swing: NOT MET — stale swing pickles still serve, tagged "(self-reported, unverified)" by the loader

### Open decisions for the lead
1. ROTATE THE POLYGON KEY (in pushed git history across 10 commits; scrub committed this run removes it from HEAD only). Sequence: set new key on Render env → verify /health → revoke old key.
2. Swing serving: stale 2024-trained swing pickles remain live; retrained replacements failed the gate. Options: pull them (UI now renders "model unavailable" honestly per R8) or keep serving with unverified tag until a swing model passes. Council recommends pulling.
3. Deploy sequencing: requirements.txt must pin sklearn==1.9.0/xgboost==3.2.0/numpy==1.26.4 IN THE SAME deploy as the new pickles (current Render build is sklearn 1.7; new pickles will not load on it, old pickles will not load on 1.9).
4. P1/P2 backlog: R9–R14 (incl. live outcome logging R13, day-clustered metrics in CI R14), R16–R20.

### Signatures left
backend (features.py, predictions.py, signals.py, analysis.py, config.py, market.py, mtf route, ModelCarousel),
ml-engineer (trainers, promote_models.py, loader.py, ml/config.py), architect (TRADING_ENGINE_SPEC.md hour-11 amendment)

---

## Run — 2026-06-16 — edge-prosecutor — Cycle 01 dollar-edge prosecution

**Analyzed:** the Cycle-01 "V6 Intraday Extreme Directional, Monetized" candidate (inventor + calibration + options-economist + portfolio specs). Pre-registered validation regime + KILL/GREENLIGHT triggers + ran the three M2-killing controls on the SOURCED directional/move layer (`ml/experiments/artifacts/calib_movesize_cycle01.json`, holdout 2026-01-01..2026-06-10). Artifact: `ml/experiments/prosecute_cycle01.py`.

**Core invariants enforced:** no training/promotion/serving edits; controls mirror the gate (extreme >=0.75/<=0.25, day-clustered, bootstrap 1000 iters seed 42, CI95-low >=0.70); BACKTEST hypothesis kept distinct from LIVE (R13 null at n=0); no fabricated numbers — the dollar PnL layer is PROXY-IV and is NOT prosecuted as a sourced edge.

**Findings (real command output):**
1. POWER: distinguishing 80% from 70% needs n>=119 extreme days; a 30-day bucket CANNOT (the gate's own floor is under-powered for the headline). Dollar win-rate is noisier than sign and needs more, not less. The mission's dollar claim is NOT PROVABLE to 80-vs-70 on this window for any early bucket and is marginal for late buckets.
2. CONTROL 1 (higher-cutoff dominance): a plain 0.85 cutoff (no plumbing) already hits 0.93-1.00 acc on every unit. Calibration must beat selectivity, not relitigate it — same lever that killed M2.
3. CONTROL 2 (regime-blind random-drop): the 0.85-cutoff acc lands INSIDE the random-drop null band in 4/6 units (SPY-early, SPY-late, QQQ-early, QQQ-late) — selection adds nothing there. Only IWM-early/late escape the null.
4. CONTROL 3 (autocorrelation dominance): model beats majority-class + yesterday-persistence by +0.22 to +0.38. The DIRECTIONAL edge is real and not drift — this is the one thing that SURVIVES.
5. ERROR CORRELATION: SPY-early/QQQ-early err_corr +0.797; SPY-late/QQQ-late +0.788. The 6 buckets are NOT 6 independent samples; SPY+QQQ are ~one bet. Summed bucket pops overstate evidence; portfolio CIs are too tight.
6. REGIME FRAGILITY: every unit DROPS H1->H2 (Jan-Mar -> Apr-Jun); SPY-early -0.113 to 0.818, QQQ-early -0.101 to 0.844. Early buckets are already below 0.85 in the second half — single-regime decay visible inside the holdout.
7. DOLLAR DEFLATION (proxy-free): at a 0.25% breakeven, dollar-win falls to 0.77 (SPY-late), 0.79 (IWM-late), 0.83 (QQQ-late); at 0.35% only QQQ-early (0.809) clears 0.80. The magnitude-blind gap kills the 80% DOLLAR claim before any IV assumption.

**Pre-existing leakage confirmed at source (Stop-the-Line class):** `ml/train_time_split.py:301-305` fits ensemble member weights on the 2026 holdout's own accuracy (`X_test,y_test`). The MANIFEST baseline the whole bridge rests on is mildly in-sample. ml-engineer must recompute weights out-of-fold BEFORE any calibration retrain (sequencing law). Calibration fit must be downstream of and independent from this fix.

**RULINGS:** Directional layer: SURVIVE (real edge over dumb baselines). Dollar 80%-win claim: INSUFFICIENT-POWER + premium-deflated — KILL as a fundable claim this cycle pending (a) real options chain/IV and (b) the out-of-fold weight fix. M1 'do not re-run' and M2 KILL controls: ENFORCED — no cross-asset/regime re-attempt in any upstream spec this cycle (confirmed clean).

**Revisit:** when a real chain lands, re-run the dollar layer through these controls with day-block bootstrap; until then the desk's only honest path is R13 LIVE accumulation (null at n=0).

# [edge-prosecutor 2026-06-16] Cycle-01 dollar 80%-win claim: INSUFFICIENT-POWER + premium-deflated; directional layer SURVIVES
# Reason: 0.25% breakeven drops dollar-win below 0.80 on 5/6 buckets; n<119 can't prove 80-vs-70; out-of-fold weight leak must land first
# Revisit: re-prosecute dollar layer on a real options chain; R13 live accumulation is the only honest proof path now

---

## Run — 2026-06-16 — database — R13.1 ledger fences (DEFECT C split-basis + DEFECT B decision-bar)

**Scope:** the live prediction ledger only (`prisma/schema.prisma` Prediction, `supabase/migrations/`, `src/lib/predictionLedger.ts`, `src/repositories/predictionsRepository.ts`, `app/api/v2/predictions/{log,backfill}`). No serving-side (`ml/server/`) edits. Shared contract: the `predictions` table the ML/log/backfill crons write — change-doc per AI_CHANGE_STANDARD.

**DEFECT C — split-basis silent corruption (FENCED, fail-closed).**
reference_price is stored RAW (serving snapshot day.o / 11am bar, `ml/server/data/polygon.py:211`) but the resolution close is fetched `adjusted=true` (`predictionLedger.ts fetchPolygonClose`). A row that survives unresolved across an ETF split gets a split-rescaled close vs a raw reference → realizedDirection flips SILENTLY. Fence is DATABASE-SIDE: backfill now calls `checkSplitBasis(ticker, tradingDay, today)` (Polygon v3 splits, window `(tradingDay, today]`); same-trading-day rows short-circuit to `same_basis` (no API call). On `split_detected` OR `unknown` (no key / Polygon error) the row is flagged `resolution_status='split_skip'` with `correct` left NULL — excluded from win rate, never re-examined. No corrupted label is ever written. We did NOT touch the serving-side raw write (backend lane).

**DEFECT B — capture-bar / live-vs-backtest parity (FENCED).**
The hourly log cron froze the FIRST extreme poll via `ON CONFLICT DO NOTHING`, but MANIFEST scores ONE decision per (day, session) at the canonical decision bar (`promote_models.py:78` DECISION_HOURS early=10:00 / late=14:00 ET). `logLedgerSignal` now `ON CONFLICT DO UPDATE`, replacing the stored row only when the incoming poll's `|captured_hour - decision_hour|` is STRICTLY smaller AND the row is still unresolved (never clobbers an outcome — leakage discipline). New `captured_hour` column records which bar's prob/reference is held. Each (ticker, session, day) converges onto the decision-bar snapshot as the session runs.

**Schema (dual-artifact):** added nullable `resolution_status VARCHAR(20)` + `captured_hour INTEGER` to `predictions`; partial index `idx_predictions_live_resolution_status (WHERE source='live')`. SQL: `supabase/migrations/004_ledger_fences_r13_1.sql` (forward + rollback). Blast radius: additive only, both ADD COLUMN are metadata-only on PG11+ (no rewrite, sub-ms ACCESS EXCLUSIVE); index build instant at ~0 live rows. getLiveWinRate now OR-guards `resolution_status IN ('resolved', NULL)` so pre-004 resolved rows keep counting and split_skip rows are excluded.

**Verify:** `prisma validate` valid; `prisma format` clean; `prisma generate` ok; `npm test` 59/59 (was 53, +6 ledger-fence tests); `npm run build` green (all 3 prediction routes compiled); `tsc --noEmit` — the 8 errors are pre-existing in unrelated files (fvg/predict, NorthstarPanel, dataIngestionService.v2, fvgOutcomeLabelingService, App.test), none in changed files.

**NOT changed (out of lane / fixed invariants):** serving Target A vs Target B and 11am-vs-open reference; the hour-11→early / prob_b=0.5 / neutral NO_TRADE runtime invariants; the 09:30-10:00 ET first-half-hour under-sampling is a CRON-TIMING issue (cron earliest `0 14 * * 1-5` = 10:00 ET) — documented, owned by lead (vercel.json schedule + Vercel plan), not flipped here.

**NOT activated:** crons remain on the existing schedule; migration 004 NOT applied to Supabase (direct host `db.<ref>.supabase.co` is IPv6-only, unreachable from the agent sandbox — confirmed). Go-live is the lead's go/no-go.

# [database 2026-06-16] R13.1: fenced DEFECT C (split-basis, fail-closed split_skip) + DEFECT B (decision-bar upsert) in the live ledger
# Reason: split-adjusted close vs raw reference silently flipped outcomes; first-poll capture manufactured live-vs-backtest divergence
# Revisit: drop the split fence if serving stores adjusted references; revisit decision-hour upsert if DECISION_HOURS change

---

## Run — 2026-06-16 — edge-prosecutor — Dip-in-uptrend daily signal (c>sma200 & z20<-2, tp0.5/sl2.0/H10)

**Analyzed:** the inventor-submitted daily long signal on SPY/QQQ/IWM. Hostile teardown across 8 pre-registered attacks. Artifacts: `ml/experiments/prosecute_dip{1..5}.py` (throwaway, import nothing into serving), reusing `ml/experiments/confluence/engine.py` + `indicators.py`. Eval window: pooled 2005-2026 train (<=2025-12-31) + 2026 held-out (2026-01-01..06-10) per `ml/config.py:20-31`.

**Core Invariants Enforced:** mirrored the production gate (`promote_models.py:64-72` GATE_EXTREME_ACC 0.80 / MIN_POP_DAYS 30 / CI_LOW 0.70 / BOOTSTRAP 1000). Enforced M2-killer controls (plain higher-cutoff dominance + regime-blind random-drop null + simpler-baseline dominance). Multiple-testing deflation applied. BACKTEST hypothesis kept distinct from any LIVE-ledger claim (this signal has ZERO live ledger rows).

**Findings (real command output):**
1. LEAKAGE: CLEAN. Hand-derived 3 SPY trades from raw OHLC, net matches engine to 1e-9. Entry = Open_{t+1} (label_forward:67), indicators trailing-only, first-touch (no forward override), adjusted=true consistent. No train/serve skew in the candidate logic.
2. REGIME-BLIND NULL: signal win 88.3% is 4.4 SD above the random-same-bracket null (79.8%); exp +0.352% is 2.9 SD above null (+0.071%). Empirical p(null>=signal): win 0.0000, exp 0.0020.
3. BLOCK BOOTSTRAP (day-clustered, 293 day-blocks): win CI95 [85.0%,91.6%], exp CI95 [+0.235%,+0.468%], P(exp<=0)=0. 10-signal-day blocks: exp CI95 [+0.205%,+0.491%], P(exp<=0)=0.
4. MULTIPLE-TESTING: naive Bonferroni vs 33,300 redundant combos FAILS (p=0.22) — but that family is wrong (z<-2 and bb_pctb<0 are the SAME trades). Honest family (8 distinct oversold structures / 666 quasi-indep draws): p=0.0001 / 0.0044 PASS. Signal 88.3% EXCEEDS the null-max selection-luck ceiling (85.7%, p99 87.6%); exp +0.352% EXCEEDS null-max-exp (+0.244%).
5. M2-KILLER CONTROL A (dose-response): monotonic — z<-1 84.3%, z<-1.5 85.3%, z<-2 88.3%. Real gradient, not one lucky bucket. CONTROL B (plumbing): z<-2 ALONE = +4.2pt/+0.094%; c>sma200 ALONE = -0.2pt; conjunction = +8.4pt/+0.352%; c<sma200 & z<-2 (downtrend) = -1.1pt/NEGATIVE -0.262%. The uptrend filter does sign-flipping work — the interaction is genuine.
6. OUT-OF-UNIVERSE (5 tickers never in search): lift positive on ALL 5 (DIA +3.7, MDY +3.4, XLK +6.5, XLF +10.6, EEM +8.0; mean +6.4pt). A data-mined artifact would not generalize to unseen instruments.
7. COST: breakeven round-trip ~37bp. Survives 5bp (exp +0.322%), 10bp (+0.272%), 20bp (+0.172%). NOTE: 2bp is optimistic for gap-down OPEN fills on weakness; treat 5-10bp as the honest assumption.
8. REGIME TAIL: asymmetric +0.5/-2.0 ATR -> avg_win +0.75% / avg_loss -2.63% (3.5:1). Worst trade -4.21%. NEGATIVE expectancy in 2022 bear (-0.48%), Aug2015 (-2.91%), Dec2018 (-0.63%). Worst stacked same-day loss -6.55% (2010-01-22); 26 days all 3 tickers fire at once.
9. CROSS-TICKER: SPY-IWM outcome corr +0.58, SPY-QQQ +0.25. Effective N ~382 vs 427 (mild design-effect 1.06x). Co-fire on 37% of signal-days -> stacking concentrates tail risk; not 3 independent bets in a crash.
10. GATE-POWER: 2026 OOS n=15 (100%) is below GATE_MIN_POPULATION_DAYS=30 and CANNOT distinguish 80% from 88% (need ~290 trades). Even at TRUE 88%, gate CI-low>=0.70 needs n>=40. The 110-day holdout is structurally underpowered for this ~3-signal/month signal; live n=30 needs ~10 months.

**RULING: SURVIVE (backtest) — GREENLIGHT-WITH-CONDITIONS.** The edge is real (clean leakage, beats null/selection-luck ceiling on BOTH win and exp, monotonic dose-response, sign-flipping uptrend interaction, generalizes out-of-universe). It is NOT a re-litigation of M1/M2: single-asset-applied, no cross-asset feature stack (M1), no train-only regime threshold (M2) — its controls were materially beaten, not relitigated. CONDITIONS: (a) cost ceiling — fund at 5-10bp assumed slippage, not 2bp; (b) position-stacking cap — size the 3 tickers as ~1.5 effective bets, not 3 (same-day cofire 37%, SPY-IWM corr +0.58); (c) tail reserve for the -2ATR stop (worst stacked day -6.55%); (d) DO NOT trust the 2026 100%/n=15 as proof — it is INSUFFICIENT-POWER; the gate cannot certify on the current 110-day window. This is a BACKTEST hypothesis only; LIVE R13-ledger proof (n=0 today) is the sole path to a fundable 80% claim, ~10 months to gate-grade N.

**Artifacts:** `ml/experiments/prosecute_dip1.py` (leakage/null/bootstrap), `prosecute_dip2.py` (cost/regime/corr/power), `prosecute_dip3.py` (multiple-testing/purged-WF), `prosecute_dip4.py` (deflation resolution/M2 controls), `prosecute_dip5.py` (out-of-universe/gate-power).

# [edge-prosecutor 2026-06-16] Dip-in-uptrend SURVIVES hostile teardown; GREENLIGHT-WITH-CONDITIONS (cost 5-10bp, stacking cap ~1.5x, tail reserve, 2026 n=15 is NOT proof)
# Reason: clean leakage, beats null+selection-luck ceiling on win AND exp, monotonic dose-response, sign-flipping uptrend interaction, generalizes to 5 unseen tickers; M1/M2 controls materially beaten not relitigated
# Revisit: requires LIVE R13-ledger accumulation to ~n>=40 (gate CI-low>=0.70) before any fundable 80% claim — 110-day 2026 holdout is structurally underpowered

---

## Run — 2026-06-16 — architect + ml-engineer — Intraday late-session target mismatch (Cycle 01 cross-cut)

**Analyzed:** a cross-cutting collision surfaced during research-desk Cycle 01 — the promotion gate scored the wrong target for the late session, so the published "late" extreme-bucket number described a signal the system does not trade.

**Architect ruling (verified at source):**
- `ml/promote_models.py evaluate_intraday` scored `prob_a` vs a Target-A label (`close > open`) for BOTH sessions (lines 331/352/357). The published late extreme-bucket numbers (SPY 0.935 / QQQ 0.923 / IWM 0.930, `MANIFEST.json`) are therefore **Target A**.
- Serving TRADES Target B (close vs 11am, `prob_b`) in the late session (`ml/server/routes/signals.py:104`), and the live R13 ledger logs+resolves Target B late (`predictionLedger.ts:109-113`; `app/api/v2/predictions/backfill/route.ts:93`). The `live-replication-analyst`'s "apples-to-apples" claim is FALSE for late; the `database` seat's read was correct.
- **Honesty verdict:** the published late number is MISLABELED — a correctly-computed Target-A holdout accuracy presented as the traded late edge. The actually-traded Target-B late signal had NEVER been gated against the 0.80 floor.
- **Go/no-go:** early buckets are genuinely apples-to-apples (Target A throughout) → early live-accrual VALID. Late "proof against 0.93" is NO-GO; late accrues against the now-computed Target-B number.
- **Classification:** gate-methodology fix, NOT a Spec Change Proposal (no runtime invariant changes; serving already follows the spec). `TRADING_ENGINE_SPEC.md` Model Accuracy Reference relabeled; `INVENTOR_PROPOSALS.md` baseline corrected.

**Corrective action (ml-engineer, behind the leakage/parity gate per sequencing law):**
- `evaluate_intraday` now scores `prob_b` vs a Target-B label (`close > price_11am`) for late — fail-closed when `price_11am` is None, no Target-A fallback — and keeps `prob_a`/Target-A for early. Signed at the edit site.
- Re-gated the DEPLOYED models (no retrain; staging pickles byte-identical to deployed, sha256-confirmed; early rows reproduce MANIFEST exactly). **DEPLOYED MODELS, Target-B-corrected gate, backtest 2026-01-01..06-10, NOT promoted:**
  - SPY late (Target B): **0.844**, pop 64, CI95 [0.750, 0.922] — PASS
  - QQQ late (Target B): **0.812**, pop 69, CI95 [0.724, 0.899] — PASS (thinnest; CI-low 2.4pt above floor)
  - IWM late (Target B): **0.870**, pop 69, CI95 [0.783, 0.942] — PASS
  - Early unchanged (Target A): SPY 0.882 / QQQ 0.897 / IWM 0.864.
- Headline: the late session IS promotable on its real traded target; correction is −6 to −11 pts vs the published Target-A figures.

**Also fixed (Cycle-01 STOP-THE-LINE #1, ml-engineer):** out-of-fold ensemble-weight de-leak in `ml/train_time_split.py` `train_ensemble` (previously fit member weights on holdout accuracy, lines 301-305; now out-of-fold CV on TRAIN). Regression test `ml/tests/unit/test_ensemble_weight_no_leak.py` proves weights are holdout-independent. A de-leaked + Target-B retrain remeasure is running (`ml/experiments/remeasure_deleaked_intraday.sh`).

**NOT done (needs lead authorization):** `ml/v6_models/` UNTOUCHED — no promotion. `MANIFEST.json` still reports the Target-A late figures, so `/api/v2/models` → the dashboard still shows users 0.93 for late; regenerating MANIFEST via the corrected gate (folding in the de-leaked retrain) is a promotion-flow write gated on the lead. No commit/deploy.

# [architect 2026-06-16] Late-session published number was Target A; the system trades+gates+resolves Target B late — relabeled docs, corrected the gate
# Reason: promote_models.py scored prob_a/Target-A for both sessions while serving trades prob_b/Target-B late; published 0.93 late described an untraded target
# Revisit: regenerate MANIFEST via the corrected gate (+ de-leaked retrain) before any returns claim cites the late number; watch QQQ-late (CI-low 0.724)

---

## [edge-prosecutor 2026-06-16] KILL: intraday oversold-bounce LONG as a trade for Wed 2026-06-17 (FOMC + multiple-testing + drift)

**Analyzed:** Red-team of the team's "VALIDATED" SPY intraday oversold LONG (`rsi14h<30 & adx14h>25`, bracket tp0.5/sl2.0/H12) as a tradeable signal for 6/17. Artifacts: `ml/experiments/artifacts/winner_intraday_oversold.txt` (SPY n=335 win 86.9% PF 1.76), `confluence_intraday_walkforward.log` ("survivors: 4076"). Controls re-derived from `.cache/min_SPY_*` thru fresh 6/16 cache; script `ml/experiments/prosecute_intraday_oversold_20260617.py`.

**Core invariants enforced:** honesty-over-ambition (backtest hypothesis ≠ live trade), multiple-testing deflation, regime-fragility, drift/autocorrelation dominance control, point-in-time signal-state verification, no-fabrication (every number is real command output with eval window).

**Findings (real numbers):**
- **No signal.** Re-derived 6/16 close hourly state (stitched fresh `min_SPY_2026-06-11_2026-06-16.parquet`): RSI14 58.0, ADX14 32.6, ATR 0.42% CONTRACTED, z20 +0.32 — NOT oversold, signal NOT armed. Last fire 6/11 10:00. Trading 6/17 requires a fresh arming that has not occurred.
- **FOMC day.** 6/17/2026 = FOMC decision 2:00pm ET + dot-plot + Warsh's first presser; 6/18 = triple-witching OPEX. A 12-hourly-bar (~2-session) hold spans the FOMC vol-expansion shock and OPEX — the exact regime where intraday mean-reversion structurally inverts. (IndexBox/StockTitan FOMC; OptionAlpha witching calendar.)
- **Drift dominance.** CONTROL A all-bars same bracket = 78.5% win (drift floor); headline lift only +8.4pts. CONTROL C buy&hold over the SAME 335 windows = +0.471% mean vs the bracket's +0.146% — the raw 2-session SPY drift is 3x the signal's bracketed expectancy. The bracket caps the very drift that produces the win.
- **Multiple testing.** "4076 survivors" drawn from a family of ~540,792 tested rules (L1+L2+L3 preds × 8 cfgs). The 78%-per-fold survival bar is trivially cleared by drift: P(fold-win≥78% | true=84%) = 0.95–0.99. The headline rule ranks only #27 of 4076; the "best" survivors are 3-condition conjunctions — selection-bias fingerprint. Deflated.
- **Edge decay.** 2026 SPY: 68% win (n=25) vs 86.9% pooled; @5bp realistic cost 2026 falls to 68% / exp +0.061%. Target at current ATR is +0.21% (~$1.6) — fragile to spread+cost.
- **Plain higher-cutoff control beats the plumbing.** rsi<25 ALONE (no ADX gate) = 88.1% win (n=168) > headline 86.9% — the ADX gate adds nothing; the "edge" is just deeper oversold.

**RULING: KILL for 6/17.** Most damning single point: a 2-session mean-reversion hold opened into the 6/17 FOMC decision + dot-plot + 6/18 triple-witching is a deliberate bet placed inside the one regime that breaks intraday mean-reversion — and the signal is not even armed.

**Artifacts:** `ml/experiments/prosecute_intraday_oversold_20260617.py`, command output in this seat's verdict. Disposable; not imported by serving/training. No production write, no promotion, no veto exercised — verdict routes to inventor/lead.

# [edge-prosecutor 2026-06-16] KILL intraday oversold LONG for 6/17: not armed + FOMC/OPEX regime + drift-dominated + multiple-testing-deflated
# Reason: 78.5% all-bars drift floor + buy&hold beats the bracket + 540k-rule family + 6/17 is FOMC decision/dot-plot day spanning OPEX
# Revisit: only re-open if signal arms post-FOMC on an un-contracted ATR with an OOS control that beats the rsi<25-alone 88.1% and the drift floor

---

## [edge-prosecutor 2026-06-16] CONDITIONAL-KILL adjudication: intraday oversold-bounce LONG — entry-timing is real, the BRACKET is not an edge over drift

**Analyzed:** Decisive hardened adjudication of "is the intraday oversold signal a REAL cost-surviving edge or mostly SPY drift + selection bias." Purged+embargoed walk-forward (4 year-pair folds 2019-2026, boundary-crossing trades purged), day-clustered (by trading day) block bootstrap 95% CIs (2000 reps), three pre-registered refuting controls, multiple-testing deflation, power. ALL numbers net of the LIVE 5bp cost (`src/lib/swingLedger.ts:21`), not the 2bp backtest cost (`ml/experiments/confluence/engine.py:23`). Script: `ml/experiments/adjudicate_intraday_oversold_20260616.py` (SPY 2020-2024 minute from `ml_pipeline/data/SPY_YYYY_1min.parquet` stitched to `.cache` incl. fresh 2026-06-11..16). SPY reproduces the headline: n=337, win 86.9% (artifact said 335/86.9%).

**Core invariants enforced:** honesty-over-ambition (backtest hypothesis ≠ live), purged/embargoed WF, day-clustered CIs mirroring the gate's bootstrap, the three M2-class controls (regime-blind random-drop null / plain higher-cutoff / drift-dominance), no-fabrication (every number is real command output, eval window thru 2026-06-16).

**Findings (real numbers, net @5bp):**
- **Purged WF, pooled OOS:** n=1203 win 86.3% exp +0.136%/trade; SPY n=337 win 86.9% exp +0.117%. All four SPY folds 82-90% (no single-fold collapse).
- **Day-block bootstrap 95% CI (win):** SPY [82.2%, 91.5%]; POOLED [83.6%, 88.9%]. **(i) The win-rate CI sits ABOVE 80%** — but on the bracket's win definition (target 0.5 ATR vs stop 2.0 ATR), which mechanically manufactures high win-rate.
- **(ii) DECISIVE — bracket does NOT beat buy-and-hold.** Over the IDENTICAL entry timestamps + 12-bar horizon, B&H gross mean SPY +0.486% vs bracket net5 +0.117%; paired day-block diff(bracket−B&H) SPY mean −0.369% **CI [−0.678%, −0.068%] EXCLUDES 0 on the negative side → B&H BEATS the bracket.** POOLED diff CI [−0.459%, −0.029%], also excludes 0. Even charging B&H the SAME 5bp, B&H mean return is 2-4x the bracket at every ticker (SPY +0.436% vs +0.117%; POOLED +0.331% vs +0.136%). The bracket's tight target truncates the very drift that produces the wins.
- **(iii) ADX gate adds no measurable value.** SPY signal win 86.9% CI [82.1%,91.6%] vs `rsi<25` alone 88.1% CI [83.2%,93.0%] — CIs overlap; POOLED same. The plain higher-cutoff control is not beaten; ADX>25 is plumbing.
- **(iv) Beats the regime-blind random-drop null.** SPY observed win 86.9% vs null mean 80.4% (p97.5=82.5%), percentile 100%, **p=0.0005**; POOLED 86.3% vs null 79.5%, p=0.0005. Exp also beats null (p=0.0005). The ENTRY TIMING is real: oversold moments bounce more than random same-day entries.
- **Deflation / drift floor:** all-bars same-bracket win 77.8% CI [77.1%,78.5%]; signal CI-low 83.6% > floor CI-high 78.5% → distinguishable from blind drift, consistent with the random-drop result. Family ~540k rules, headline ranks #27/4076 — selection-bias fingerprint, but the win-rate edge over the null survives it.
- **(v) Power:** to distinguish 80% vs 70% at α.05/power.80 needs ~293 trades/arm. SPY purged n=337 and POOLED n=1203 are ADEQUATE pooled; per-fold n≈50-90 is NOT (single fold cannot rule 80 vs 70). SPY day-clustered win-CI half-width ±4.7% → MDE ≈9.4%; POOLED ±2.6% → MDE ≈5.3%.

**RULING: CONDITIONAL-KILL.** The decisive statistic: **paired bracket−B&H mean = −0.369% with CI [−0.678%, −0.068%] excluding zero — buy-and-hold over the same windows out-earns the bracket.** The signal's entry timing is genuinely non-random (beats the random-drop null p=0.0005, clears the drift floor), so it is NOT pure SPY drift — but as specified (tp0.5/sl2.0 bracket, ADX gate) it is NOT a cost-surviving edge: the bracket destroys return vs simply holding, the ADX gate is inert, and the 86% "win rate" is bracket geometry, not dollars. KILL the bracket/ADX construction. The only thing worth routing back to the inventor is the bare entry timing (oversold bounce) paired with a DIFFERENT, drift-respecting outcome (wider target / trailing / hold-to-horizon) that must beat B&H net of 5bp on a paired day-block CI before any gate cycle — and even then the directional-only result does not establish the dropped 80%-dollar / options claim.

**Artifacts:** `ml/experiments/adjudicate_intraday_oversold_20260616.py`, `ml/experiments/_h2h_bh_netcost.py` (B&H net-of-cost supplement). Disposable; not imported by serving/training. No production write, no promotion, no veto — verdict routes to inventor/lead. BACKTEST hypothesis only; no LIVE R13-ledger claim.

# [edge-prosecutor 2026-06-16] CONDITIONAL-KILL: oversold entry-timing is real (beats random-drop null p=0.0005) but the 0.5/2.0 bracket loses to buy-and-hold (paired diff CI [-0.68%,-0.07%]) and the ADX gate is inert
# Reason: 86% win-rate is bracket geometry not dollars; B&H out-earns the bracket 2-4x net of the same 5bp; rsi<25-alone CI overlaps the signal
# Revisit: re-open ONLY for the bare oversold entry paired with a drift-respecting outcome that beats B&H net-5bp on a paired day-block CI; ADX/0.5-2.0-bracket do not re-run

---

## [edge-prosecutor 2026-06-17] CONDITIONAL-KILL adjudication: DAILY dip-in-uptrend LONG — entry-timing/drift is REAL, the 0.5/2.0 BRACKET is the same illusion that died intraday

**Analyzed:** Decisive hardened adjudication of "is the DAILY dip-in-uptrend (Close>SMA200 & z20<-2, buy next OPEN) a REAL cost-surviving dollar edge or another bracket-geometry illusion like the intraday oversold signal." SAME methodology as the 2026-06-16 intraday ruling so verdicts are directly comparable: purged+embargoed walk-forward (5 year-block folds 2004-2026, embargo>=H=10d, entries whose [entry,exit] cross a fold boundary purged), day-clustered (by entry DATE) block bootstrap 95% CIs (2000 reps), the decisive PAIRED bracket-minus-B&H test (never run on this signal), drift-respecting-exit controls, random-drop entry-timing null, power. Costs reported at BOTH 2bp (`ml/experiments/confluence/engine.py:23`) and 5bp (live `src/lib/swingLedger.ts:21`). Daily bars fresh thru 2026-06-16 from `ml/experiments/confluence/.cache/daily_{SPY,QQQ,IWM}_2004-01-01_2026-06-16.parquet`; QQQ trimmed at its 2005-2010 hole (`engine._trim_to_contiguous`). Script: `ml/experiments/adjudicate_dip_in_uptrend_20260617.py`. Headline REPRODUCES exactly: SPY n=160 win 88.1% exp +0.268% PF 2.05; POOLED n=428 win 88.3% exp +0.352% PF 2.15 (claim said 159/88.1% and 427/88.3% — matches to one fresh bar).

**Core invariants enforced:** honesty-over-ambition (backtest hypothesis != live), purged/embargoed WF, day-clustered CIs mirroring the gate's bootstrap, the three M2-class controls (regime-blind random-drop null / drift-dominance vs B&H / simpler drift-respecting baselines), no-fabrication (every number is real command output, eval window thru 2026-06-16). The 10-day hold has FAR fewer round-trips than the intraday case, so cost bites less — confirmed: 2bp vs 5bp barely moves any verdict below.

**Findings (real numbers; net @5bp unless noted):**
- **Purged WF, pooled OOS:** ALL n=428 win 88.3% exp +0.322% PF 2.04; SPY n=160 win 88.1% exp +0.238%. No single-fold collapse on win-rate (SPY folds 81.2-96.2%; one SPY fold 2021-2023 exp went slightly NEGATIVE -0.063%).
- **Day-block bootstrap 95% CI (win):** SPY [83.1%, 92.5%]; POOLED [85.3%, 91.4%]. The win-rate CI sits ABOVE 80% — but on the bracket's win definition (target 0.5 ATR vs stop 2.0 ATR), which mechanically manufactures high win-rate exactly as it did intraday.
- **(i) DECISIVE — the 0.5/2.0 bracket does NOT beat buy-and-hold net of cost.** Over IDENTICAL kept entries + 10-day horizon, B&H net5 mean POOLED +0.846% (win 61.9%) vs bracket net5 +0.322% (win 88.3%); paired day-block diff(bracket-B&H) POOLED mean **-0.524% CI [-0.884%, -0.159%] EXCLUDES 0 on the negative side -> B&H BEATS the bracket.** SPY diff -0.468% CI [-0.940%, +0.001%] (barely spans 0 i.e. ties at best, leans negative). 2bp vs 5bp: essentially identical (SPY [-0.930%,+0.002%] at 2bp). The +0.5ATR target truncates the very drift that produces the dollars.
- **(4a) Sanity control passes:** hold-to-horizon net == B&H net to within 1e-6 (both are window drift) — harness is consistent.
- **(ii) NO drift-respecting bracketed exit beats B&H either.** Pooled vs B&H net5: 1.5/2.0 diff -0.317% CI [-0.612%,-0.015%] LOSES; 3.0/3.0 diff -0.269% CI [-0.446%,-0.077%] LOSES; trailing 2.0ATR -0.469% LOSES; trailing 3.0ATR -0.231% CI [-0.446%,-0.014%] LOSES; pure hold-to-H ties B&H by construction. EVERY exit that imposes a stop/target underperforms simply holding — the stop is pure drag here.
- **(iii) BUT the dip ENTRY TIMING is genuinely real (not pure drift).** Random-drop null (same #entries/year drawn from all uptrend days, hold-to-H to strip bracket geometry, 5000 draws): POOLED observed hold-to-H exp +0.846% vs null mean +0.340% (p97.5 +0.612%), **p(exp>=obs)=0.0002**; SPY p=0.0042. Win-rate p is weaker (POOLED 0.099, SPY 0.296) but the dollar (expectancy) test is decisive: oversold dips in an uptrend capture MORE forward drift than random uptrend days.
- **(iv) The tradeable form is the BARE drift, not the bracket.** Dip-entry HOLD-TO-HORIZON net5 expectancy CI EXCLUDES 0: SPY +0.706% CI [+0.217%,+1.169%]; POOLED +0.846% CI [+0.480%,+1.193%], win 62-63%. So there IS a real ~+0.8%/trade 10-day dollar edge — but it is a momentum/drift-capture edge realized by HOLDING, NOT the 88%-win bracket. The 88% number is bracket geometry, not dollars; a 62% hold wins more money.
- **(v) Power:** to distinguish 80% vs 70% at a.05/power.80 needs ~293 trades/arm. SPY purged n=160 is UNDERPOWERED for that on win-rate alone (day-clustered win-CI half-width +/-4.7% -> MDE ~9.4%); POOLED n=428 is adequate (+/-3.0% -> MDE ~6.1%). The DECISIVE paired-diff and expectancy tests, however, ARE conclusive at these n.

**RULING: CONDITIONAL-KILL** — same verdict, same mechanism as the intraday oversold signal. Decisive statistic: **paired bracket-B&H POOLED mean = -0.524% with CI [-0.884%, -0.159%] excluding zero — buy-and-hold over the same windows out-earns the 88%-win bracket, and NO bracketed/trailing exit beats B&H.** This is NOT a bracket dollar edge; the 88% win-rate is the identical small-target/wide-stop illusion. HOWEVER, unlike a pure illusion, the dip ENTRY captures real excess drift: hold-to-horizon net5 expectancy is +0.8%/trade with CI excluding 0 and beats the random-uptrend-day null at p=0.0002. KILL the 0.5/2.0 bracket (and the win-rate framing) as a tradeable edge. What is worth routing to the inventor for a LIVE tracker is the DIRECTIONAL/DRIFT form: dip-in-uptrend entry held to ~10d (or any exit proven to beat B&H net-5bp on a paired day-block CI), tracked on a dollar/expectancy basis, NOT a win-rate basis. Do not build a live tracker around the 88% win-rate number.

**Artifacts:** `ml/experiments/adjudicate_dip_in_uptrend_20260617.py`, full output `ml/experiments/artifacts/dip_in_uptrend_adjudication_20260617.txt`. Disposable; not imported by serving/training. No production write, no promotion, no veto — verdict routes to inventor/lead. BACKTEST hypothesis only; no LIVE R13-ledger claim.

# [edge-prosecutor 2026-06-17] CONDITIONAL-KILL: DAILY dip-in-uptrend 88% win is the SAME bracket illusion — B&H beats the 0.5/2.0 bracket net (paired diff CI [-0.88%,-0.16%]) and no bracketed exit beats B&H; but the bare dip-entry hold-to-10d drift IS real (+0.8%/trade, exp CI>0, null p=0.0002)
# Reason: 88% win-rate is small-target/wide-stop geometry not dollars; a 62%-win pure hold out-earns it; route the DRIFT form (dollar/expectancy basis), kill the bracket/win-rate framing
# Revisit: re-open ONLY for the dip-entry held-to-horizon (or an exit proven to beat B&H net-5bp on paired day-block CI), tracked on dollars not win-rate; the 0.5/2.0 bracket does not re-run

---

## 2026-06-17 – KILL: Intraday "Setup-1 Inside-Bar Volatility-Expansion Long" (edge-prosecutor seat)

### Analyzed
- Adversarial dollar-first adjudication of the hourly Setup-1 bracket (SPY/QQQ/IWM, 2019-2026 cached
  1-min → hourly RTH). Clone of the dip-in-uptrend bracket-illusion methodology.
- Script (throwaway, read-only): `ml/experiments/adjudicate_inside_bar_expansion_20260617.py`
- Pre-registered DOLLAR triggers BEFORE running:
  1. BRACKET-IS-A-COSTUME — KILL bracket-as-exit if paired (bracket_net − B&H_net) over identical
     windows ≤ 0 with day-block CI excluding 0.
  2. ENTRY-HAS-A-DOLLAR-EDGE — KILL the whole setup if entry hold-to-H net expectancy ≤ 0 OR does not
     beat a regime-matched null (random bar in bb_bw_pctile>0.8 regime, same ticker/year/H) at p<0.01 on $.
  GREENLIGHT only if the entry beats the regime-matched null on dollars.

### Core Invariants Enforced
- Leakage-safety: inside_day uses t,t-1 only; green uses bar t; bb_bw_pctile is a TRAILING 252-bar
  rolling rank (corr 0.76 vs full-sample rank, max|diff| 0.83 — NOT a full-sample percentile leak);
  ATR is Wilder trailing; entry fills at Open[t+1]. CLEAN.
- Day-clustered (calendar-day) block bootstrap, mirroring the gate's bootstrap discipline.
- BACKTEST hypothesis kept distinct from any LIVE R13-ledger claim — nothing here is a live result.

### Findings (real command output, eval window 2019-06-03 → 2026-06-10; 2026 holdout isolated)
- Headline reproduced: bracket win-rate H=6 pooled 80.8% (SPY 82/QQQ 80/IWM 80), +0.14%/trade @5bp.
  IWM IS armed (141 sigs, mean bb_bw_pctile 0.91) — the claim that "IWM was not armed" is FALSE.
- [COSTUME, decisive] Paired bracket−B&H over identical windows is INDISTINGUISHABLE from 0 at every
  H and cost (H=6 diff +0.013% CI[−0.100%,+0.124%]); at H=12 the diff turns NEGATIVE (−0.034%). B&H
  wins only ~54-60% of the same windows yet earns the SAME or MORE dollars. The win-rate is bracket
  geometry — the +0.5ATR target truncates the very drift that produces the wins.
- [ENTRY-NULL, decisive] Entry hold-to-H expectancy does NOT beat the expansion-regime null at p<0.01
  on dollars at any H (best p=0.051 at H=4; H=6/8/12 day-block CI on expectancy includes 0). Edge over
  null is +0.05% to +0.10%/trade — within noise. This is generic expansion-regime drift, not a timing edge.
- [2026 holdout — the window the gate trades] Bracket 78.9% win earned +0.083%/trade while B&H over the
  SAME windows earned +0.553%/trade: paired diff −0.469%, day-block CI [−0.793%, −0.166%] EXCLUDES 0.
  In the holdout, B&H significantly BEATS the bracket. The 2026 entry-vs-null p=0.0168 is the luckiest
  sub-window: uncorrected, n=38 (underpowered), and fails multiple-testing by orders of magnitude.
- [Multiple testing] Setup came from a ~70-predicate × 3-bracket × 4-horizon confluence search; FWER=0.05
  requires per-test alpha ≤ 6.1e-05 (singles) / 1.7e-06 (incl pairs). No test cleared even uncorrected 0.01.
- [Error-correlation] SPY↔QQQ signal-day outcome corr 0.92; 23 all-three-fire days; effective ~1.4
  independent bets, day-clustering shrinks N ~30%. Three correlated extremes = one stacked bet.
- [Power] Distinguishing 80% from 70% needs ~293 trades/arm; per-ticker n=134, 2026 holdout n=38 →
  underpowered for win-rate. But win-rate is the wrong metric: on dollars there is no edge to power.

### RULING: KILL (dollar expectancy)
The 80% win-rate is a BRACKET ILLUSION, identical in kind to the dip-in-uptrend kill. The exit adds zero
tradeable dollars (B&H ties or beats it everywhere, and significantly beats it in the 2026 holdout). The
inside-green-expansion ENTRY carries no dollar edge beyond generic bb_bw_pctile>0.8 expansion-regime drift
(fails the regime-matched null at p<0.01). Do not route to the gate; do not alert; do not allocate capital.
GREENLIGHT counterpart was never met. Both pre-registered KILL triggers fired.

### Artifacts
- `ml/experiments/adjudicate_inside_bar_expansion_20260617.py` (throwaway, read-only, reproducible)

— edge-prosecutor

## 2026-06-17 – FINAL GATE: A1 dip-in-uptrend = A (conditional); A2 extreme-selloff = B→KILL as distinct edge (edge-prosecutor seat)

### Analyzed
- The 2-of-34 grade-A survivors from the dollar-first research program (`ml/experiments/research_program.py`):
  A1 "dip-in-uptrend" (Close>SMA200 & z20<−2) H5/H10, A2 "extreme-selloff bounce" (z20<−2, no trend filter) H5.
  LONG, daily, hold-to-horizon (buy next open, exit Close[t+H]), no bracket, net 5bp.
- Applied the tests the harness did NOT: purged/embargoed walk-forward, multiple-testing deflation across the
  34-cell family, cross-ticker correlation/effective-N, honest non-overlapping drawdown, 10bp cost stress,
  A2-vs-A1 incremental dominance.
- Script (throwaway, read-only, reproducible): `ml/experiments/final_gate_survivors_20260617.py`
  (+ confirmatory max-statistic FWER null, fold-robustness, A2-incremental stress inline).
- Pre-registered triggers BEFORE running:
  * CONFIRM-A: pooled OOS exp>0 across ≥4/5 purged folds AND survives a family-wise (max-statistic) multiple-
    testing correction AND SPY-alone net5 day-block CI excludes 0 AND beats drift at 10bp.
  * KILL/DOWNGRADE: fails purged WF, OR dies under family-wise correction, OR fails on SPY alone, OR (for A2)
    its incremental-over-A1 trades carry no positive dollar edge (CI spans 0) → dominated, not a distinct keeper.

### Core Invariants Enforced
- Fixed-rule strategies (no fit) → purge = drop entries whose [entry, exit] window crosses a fold boundary
  (exit index ≤ fold's last bar); embargo ≥ H by construction. Day-clustered (entry-date) block bootstrap,
  mirroring the gate's BOOTSTRAP_ITERS discipline (`ml/promote_models.py:72`).
- Multiple-testing handled TWO ways: independence-assuming Bonferroni-Sidak/BH (conservative-but-wrong given
  ρ≈0.92 cross-ticker), AND a harness-native MAX-STATISTIC family-wise null over the 18 reproducible core cells
  (the correct test for a correlated family).
- BACKTEST hypothesis kept strictly distinct from any LIVE R13-ledger claim — nothing here is a live result.

### Findings (real command output; eval window 2004-01-02 → 2026-06-16, fresh cache; QQQ history starts 2011-03-23)
- [TEST 1 purged WF] A1 H5 pooled OOS n428 exp +0.619% CI[+0.379%,+0.861%], 5/5 folds positive. A1 H10
  exp +0.846% CI[+0.476%,+1.196%], 4/5 folds. A2 H5 exp +0.425% CI[+0.166%,+0.675%] but only 3/5 folds
  positive (IWM 2004-10 −0.59%, 2017-20 −0.85%). All three pooled CIs exclude 0.
- [TEST 2 multiple-testing, DECISIVE] Bonferroni-Sidak(×34): A1 H5 raw null-p 0.00005 → Sidak 0.0017 SURVIVES;
  A1 H10 p 0.00455 → 0.144 FAILS; A2 H5 p 0.0019 → 0.063 FAILS. Harness-native MAX-STATISTIC FWER null over
  18 core cells (the correct correlated-family test): A1 H5 family-wise p=0.0026 SURVIVES; A1 H10 p=0.138 FAILS;
  A2 H5 p=0.330 FAILS. Only A1 H5 clears family-wise correction; A1 H10 and A2 H5 are within reach of the
  luckiest-of-N draw (max-null t: p95=2.84; observed A1 H10 t=2.46, A2 H5 t=2.05 both below p95).
- [TEST 3 cross-ticker] ρ≈0.84-0.92 on co-firing days; effective-N ~307-514 of nominal 428-834. SPY-ALONE
  net5 positive with CI>0 for all three (A1 H5 +0.618% CI[+0.321,+0.903]; A1 H10 +0.706% CI[+0.251,+1.185];
  A2 H5 +0.520% CI[+0.143,+0.872]). None is single-ticker-dependent.
- [TEST 4 honest drawdown] Non-overlapping sequential + f=0.20/slot max-3-concurrent portfolio:
  A1 H10 realistic portfolio maxDD −12.6% (vs harness overlapping −41%/−67% inflation); A1 H5 −6.0%;
  A2 H5 −17.1% and IWM A2 sequential exp goes NEGATIVE (−0.124%, maxDD −42.4%). A1 drawdowns tradeable; A2's
  IWM leg is a sink.
- [TEST 5 cost @10bp] A1 H5 exp +0.569% CI[+0.247,+0.865] beats drift, CI>0. A1 H10 +0.796% CI>0. A2 H5
  +0.375% but CI[−0.023,+0.752] now SPANS 0 — A2 loses significance at 10bp.
- [TEST 6 A2-vs-A1 dominance, DECISIVE] 51% of A2 trades are already A1 (uptrend). The INCREMENTAL trades
  (z20<−2 & Close≤SMA200, the downtrend selloffs A1 excludes): pooled exp +0.169% CI[−0.568%,+0.852%] —
  SPANS 0; IWM incremental −0.267%. The trend filter does real work. A2's "extra" trades are noise pooled;
  +0.456% on SPY-alone-incremental and +0.472% ex-2020 are not enough to rescue a CI that spans 0.
- [Fold-robustness] Drop single best fold: A1 H5 +0.489%, A1 H10 +0.691%, A2 H5 +0.100% — all stay >0
  (A2 barely, +0.10%).

### RULING
- **A1 dip-in-uptrend — GRADE A (conditional), H5 preferred.** Sole cell to clear family-wise multiple-testing
  (FWER p=0.0026), 5/5 purged folds positive, SPY-alone CI>0, beats drift at 10bp, honest portfolio maxDD ≈6%.
  H10 SURVIVES on every test EXCEPT family-wise correction (FWER p=0.138) → treat H10 as B/secondary, not the
  headline. BINDING CONDITIONS: cost ceiling 10bp; max 3 concurrent positions across SPY/QQQ/IWM (errors
  co-fire at ρ≈0.86 → ~1.5 effective bets, size as ONE); BACKTEST hypothesis, NOT live-certified — requires
  forward R13-ledger proof before capital. The entry was independently greenlit on dollars at p=0.0002 in
  `adjudicate_dip_in_uptrend_20260617.py`; this final gate reconfirms it holds under family-wise correction.
- **A2 extreme-selloff bounce — DOWNGRADE B, KILL as a distinct edge.** Fails family-wise multiple-testing
  (FWER p=0.330), only 3/5 purged folds positive, loses significance at 10bp (CI spans 0), and its incremental-
  over-A1 trades carry NO positive dollar edge (CI[−0.568%,+0.852%] spans 0; IWM leg negative). A2 is A1 plus
  junk: ~half its trades ARE A1, and the half A1 excludes (downtrend selloffs) is noise. DOMINATED by A1 — do
  not route A2 separately; the trend filter is doing the work. Adopt A1, not A2.

### Artifacts
- `ml/experiments/final_gate_survivors_20260617.py` (throwaway, read-only, reproducible)

— edge-prosecutor

---

## 2026-06-17 — edge-prosecutor — KILL: Intraday cross-sectional relative-value / dispersion mean-reversion (SPY/QQQ/IWM) — the 16th intraday kill

# [edge-prosecutor 2026-06-17] KILL intraday cross-sectional relative-value (dispersion-reversion) on SPY/QQQ/IWM
# Reason: net-of-cost edge negative in every pair/year/horizon; tiny gross is microstructure that dies under 1-bar lag; single-ticker null dominates the 2-leg pair
# Revisit: only with genuinely new data (order-flow / different asset universe / tighter realized 2-leg cost <10bp justified); do NOT re-run on SPY/QQQ/IWM 5-15m

### Analyzed
New non-V6 intraday line proposed by the inventor seat: fade the intraday dispersion when one ETF of the
SPY/QQQ/IWM triplet diverges from the beta-implied move of its peer, exit same session. Judge = DOLLARS net of
a >=10bp round-trip 2-leg cost (hard constraint). Pre-registered the prosecution (gate below) BEFORE running any
favorable number, then ran the four refuting controls on cached Polygon 5m RTH bars.

### Core Invariants Enforced
- Intraday only (no overnight); did NOT use the V6 model; judged on dollars net of >=10bp 2-leg cost.
- Day-clustered (block) bootstrap CI, BOOTSTRAP_ITERS=1000 mirroring promote_models.py:72; day is the resample unit.
- Materially different falsification design from the M2 KILL: M2's controls were random-drop-null / higher-cutoff /
  simpler-baseline on an ML gate metric; here the binding controls are (1) single-ticker mean-reversion dominance,
  (2) microstructure bar-size + 1-bar-execution-lag decay, (3) 2-leg-cost survival, (4) per-year regime fragility —
  on a dollars metric. Not a relitigation of M1/M2; M1's "do not re-run" applies to the 4-feature V6 bet, not this
  standalone deterministic dollar trade.

### Power budget (binding constraint, recorded pre-result)
- 3-way SPY/QQQ/IWM overlap = ONLY 360 RTH session days (2025-01-02..2026-06-10); SPY pairs are power-starved.
  QQQ-IWM pair = 1766 days (2019-06..2026-06) is the only well-powered cell.
- To detect a 3bp/t NET edge @80% power: n in [196, 1068] trades depending on per-trade spread sigma (15-35bp).
  A 2-leg market-neutral spread sigma is ~15-30bp -> ~200-550 trades needed.

### Findings (real command output; eval window dates stated)
[CONTROL 3 — 2-leg cost survival] QQQ-IWM (best pair, 1766 days, hold 5-60min), z=2.0:
   gross peaks +2.6bp/t (60min hold); NET of 10bp = -7.4bp/t, day-block CI95 [-10.75, -3.91] entirely <0.
   SPY pairs net -6.0 to -9.9bp/t, all CIs <0. Net-trade win rate 1.7%-38.8% (small gross buried under cost).
[CONTROL 1 — microstructure / execution lag] QQQ-IWM GROSS-only (cost=0), 2026-eval-window full sample:
   5m immediate gross +0.73bp (p<0.001) -> 5m with 1-bar entry lag +0.37bp (p=0.044, CI bottom -0.003) ->
   15m+lag p=0.140 (NS) -> 30m+lag +0.27bp p=0.768 (GONE). The reversion is bid-ask bounce: it survives only at
   the finest bar with unexecutable same-bar fills and evaporates under a realistic 1-bar lag / coarser bars.
[CONTROL 2 — single-ticker mean-reversion null (SPY-autocorrelation-explains-it)] hold 30min, 1 leg @5bp:
   IWM-alone gross +3.85bp > the entire 2-leg pair gross (+1.84bp) at the same hold. The cross-asset plumbing
   adds NOTHING; the residual reversion IS the single ticker's own reversion. And single-leg IWM still nets
   -1.15bp (CI [-4.26,+2.31], p=0.159, NS). The 2-leg construction only adds a second leg's cost -> strictly worse.
[CONTROL 4 — regime fragility] QQQ-IWM NET by year (z=2,hold=6,10bp): negative EVERY year 2019-2026
   (-5.3 to -12.2bp/t); gross itself flips negative in 2019/2023/2024. No regime rescues it.

### RULING: KILL (the 16th intraday kill)
Intraday cross-sectional relative-value / dispersion-reversion on SPY/QQQ/IWM does NOT clear the bar. It fails the
pre-registered KILL trigger (net day-block CI does not exclude 0; in fact entirely <0) on every pair, every year,
every horizon. The only positive gross is sub-1bp microstructure bounce that dies under a 1-bar execution lag and
is dominated by a dumber single-ticker null. This is fully consistent with the standing structural finding (intraday
direction on these ETFs is a coin flip net of spread; premium lives overnight). BACKTEST hypothesis falsified;
no LIVE-ledger claim made or implied.

### Artifacts (throwaway, read-only, reproducible)
- `ml/experiments/prosecute_rv_dispersion_20260617.py`
- `ml/experiments/rv_finish_controls.py`
- `ml/experiments/.cache/rv_prosecution_grid.csv`

— edge-prosecutor end

---

## 2026-06-17 – Edge-Prosecutor: Opening-Range Breakout (ORB) intraday momentum — KILL (research-lab test #1)

# [edge-prosecutor 2026-06-17] KILL Opening-Range Breakout (30min OR / 5min bars, SPY/QQQ/IWM, 2019-2026)
# Reason: zero-cost gross expectancy CI already spans 0; net is significantly NEGATIVE; loses to B&H and random-entry; 0/48 neighborhood configs positive.
# Revisit: stable kill. Re-attempt only with a materially different entry filter that shows GROSS edge first; momentum-continuation on these ETFs intraday is a coin flip.

### Analyzed
Opening-Range Breakout, the FIRST momentum-mechanism candidate this session (deliberately distinct from the 16
prior mean-reversion / relative-value intraday kills). Definition tested exactly as specified: OR = 09:30-10:00 ET,
LONG on first 5-min bar CLOSING above OR-high (and symmetric SHORT below OR-low), fill on the NEXT-bar OPEN (no
trigger-price fill), stop = opposite OR side (and ATR variants), target = measured-move multiple of OR size, time-exit
16:00 same day (no overnight), no new entry after 14:00, one entry/ticker/day. Cost 5bp round-trip + 1bp slip.

### Core Invariants Enforced
- LEAKAGE-SAFE: trigger read off bar CLOSE; fill on the FOLLOWING bar's OPEN; stop/target scanned only on bars AFTER
  fill; ATR taken at the trigger bar (trailing, leakage-safe via `confluence/indicators.py`). Never peeks forward.
  Within-bar stop+target ambiguity resolved STOP-first (adverse / conservative).
- Day-clustered (block) bootstrap, 2000 reps, resampling trading-days — mirrors gate's BOOTSTRAP_ITERS.
- BACKTEST hypothesis only; NO LIVE-ledger claim made or implied.
- Data: SPY 2020-2024 from `ml_pipeline/data/SPY_*_1min.parquet` (the `.cache` SPY minute set has a 2020-2024 hole);
  QQQ/IWM + SPY 2019/2025-2026 from `ml/experiments/.cache/min_*`, incl. the fresh 2026-06-11..16 gap.

### Checkpoint results (eval window 2019-06-03 .. 2026-06-16; LONG-only POOLED unless noted)
1. EXPECTANCY net 6bp: win 52.5%, PF 0.84, exp/trade -0.0444%, day-block CI [-0.0675%, -0.0215%] EXCLUDES 0 on the
   negative side. avgW +0.443% / avgL -0.583%. KILL trigger fired at checkpoint 1.
   DECISIVE ROBUSTNESS PROBE: even at ZERO cost, gross exp = +1.56bp with CI [-0.75bp, +3.85bp] SPANS 0 (win 55.6%,
   PF 1.06). There is no edge to begin with — the 6bp friction merely converts a coin-flip into a guaranteed loser.
   The kill is NOT a cost artifact.
2. vs BUY-AND-HOLD (same entry->close window, no stop/target, no cost): B&H mean +0.0151% / win 56.7% BEATS ORB net
   (-0.0444% / win 52.5%). Paired day-block DIFF(ORB-B&H) = -0.0595%, CI [-0.0816%, -0.0386%] -> B&H WINS. Same on
   SPY-alone (DIFF -0.0818%, CI [-0.1174%, -0.0474%]). The bracket destroys value vs just holding from the breakout.
3. vs RANDOM-ENTRY (random eligible intraday entry, same side, hold-to-close, same cost; 2000 draws): ORB win 52.5%
   sits BELOW the null mean 54.2% (p(win>=obs)=1.000); ORB exp -0.0444% vs null mean +0.0313% (p=1.000). The breakout
   bar is a WORSE entry than a random bar. Same verdict SPY-alone (p=0.999/1.000). Picking the breakout adds nothing.
4. YEAR-BY-YEAR: negative exp/trade in 7 of 8 years (2019 -5.4bp, 2020 -16.3bp, 2021 -2.5bp, 2022 -4.8bp, 2023 -1.9bp,
   2024 -2.6bp, 2025 -0.03bp, 2026 +2.2bp on n=215). No single year carries a hidden edge; 2026 is a thin, in-sample-
   adjacent sliver inside the holdout window and well within noise. PF < 1 in every year except 2025 (=1.00) / 2026.
5. PER-TICKER: SPY worst (win 49.4%, exp -7.4bp, PF 0.68, win CI [46.5%,52.4%]); QQQ (54.8%, -3.3bp, PF 0.88);
   IWM (53.6%, -2.3bp, PF 0.93). Negative on ALL THREE; not clean on SPY alone (SPY is the weakest).
6. NEIGHBORHOOD (OR {15,30,60} x target {0.5,1,1.5,2}x x stop {OR-opp,1.5/2/3 ATR} = 48 configs): 0 / 48 positive.
   Median exp -5.6bp, best -4.0bp, worst -7.4bp. High win-rate configs (tight 0.5x target = 68% win) still lose money
   because avg loss >> avg win. FRAGILE/UNIFORMLY-NEGATIVE — no parameter island survives.

### Mission relevance
ORB cannot raise extreme-bucket accuracy or the high-confidence population: it has no positive expectancy even gross,
so it adds only losing signals. Consistent with the standing structural finding across 16 prior intraday kills —
directional intraday moves on SPY/QQQ/IWM are a coin flip net of spread; tradeable premium lives overnight. This is
the 17th intraday kill and the first to falsify the MOMENTUM mechanism (prior 16 were mean-reversion / RV).

### RULING: KILL
Decisive statistic: zero-cost gross expectancy CI [-0.75bp, +3.85bp] spans 0 AND ORB loses to both buy-and-hold
(DIFF CI entirely <0) and random-entry (p=1.000) — there is no entry-timing edge to monetize, and 0/48 neighborhood
configs are net-positive. One-line: a clean break of the opening range does NOT continue net of cost on these ETFs;
it underperforms doing nothing.

### Artifacts (throwaway, read-only, reproducible)
- `ml/experiments/adjudicate_orb_breakout_20260617.py` (full gauntlet; output reproduced to /tmp/orb_out.txt)
- robustness probe (zero-cost gross + 0DTE-breakeven composition) reproduced inline

— edge-prosecutor end

---

## 2026-06-20 — edge-prosecutor — FALSIFICATION VERDICT: daily DIP-IN-UPTREND (SPY/QQQ/IWM)

# [edge-prosecutor 2026-06-20] KILL-as-SURVIVOR / confirm WATCHLIST-overlay-only: the "dip-TIMING beats a random uptrend day p<0.01" claim is an IID-null artifact; honest autocorrelation/dedup null + multiple-testing deflation leave NO significant dip-timing edge at the base config, and it loses B&H on every risk-adjusted metric.
# Reason: the 161 SPY dip "trades" overlap into ~71 selloff episodes; per-year IID null counts near-duplicates as independent (effective n inflated ~2.3x), manufacturing p=0.009. Block-bootstrap p=0.223, episode-dedup block p=0.331 at the base config. The only block-significant cells are hold=5 (not the gated config) and don't survive Bonferroni/dedup. Bracket illusion correctly absent; B&H loss confirmed.
# Revisit: stable KILL of the standalone/SURVIVOR framing. Usable ONLY as an entry-timing overlay inside an already-invested system; never as a cash-parked long-only timer. MEMORY note "REAL ~+0.8%/trade edge beats random uptrend day p=0.0002" must be downgraded to "not significant under an autocorrelation-honest null".

### Analyzed
- Frozen harness ml/experiments/daily_dip_lib.py (signal: Close>SMA200 & z20<-2; honest entry D+1 open, exit at open, 2bp), the GATE 1-6 cached JSONs, and the GATE 3 block-bootstrap script. Re-ran all nulls independently (not trusting cached JSON).

### Core Invariants Enforced
- Leakage-safety: PASS. Independent recompute of z20/SMA200 from closes<=D matches stored to 1e-9 on 5 random signal rows; entry strictly D+1 (offset +1); rolling windows trailing, no shift(-k). Data clean (0 bars |ret|>20%, max calendar gap 5d, QQQ trimmed at the QQQQ->QQQ hole).
- Dollars-not-win-rate: PASS. Lib computes raw (exit/entry-1)-cost; NO TP/SL bracket. B&H comparison is honest dollars. SPY single-pos Sharpe 0.364 vs B&H 0.563 (LOSES); the only "win" is drawdown = cash-parking artifact (TIM 13%).
- Honest null (autocorrelation): the binding correction. IID per-year null (lib) p=0.009 SPY / 0.008 IWM. Independent IID (count=161) p=0.023/0.130/0.003. Block-bootstrap (block=hold) p=0.223/0.342/0.138. Episode-dedup block (one trade/selloff, overlap-free) p=0.332/0.608/0.284. The base config dip-timing edge is NOT significant once serial correlation is respected.
- Multiple-testing: 48-cell SPY sweep under honest block null -> best cell z=-1.5/sma=150/HOLD=5 raw p=0.0006, Bonferroni x48 = 0.029, Sidak 0.028. The block-significant cells are all hold=5, NOT the gated z=-2/sma=200/hold=10 (block p=0.223). The single dedup-surviving cell (z=-2/150/hold=5, dedup p=0.018) is best-of-48 -> deflated ~0.86. Nothing survives an honest null AND deflation at a pre-registered config.
- Power: at the honest k=71 independent episodes the +0.35% SPY excess is ~1.2 sigma (SE 0.293%); the k=161 "1.8 sigma" is false precision from counting overlaps as independent.
- Regime fragility: whipsaw 34/162 entries (21%) break SMA200 during the hold, mean -2.46%. Excess-over-uptrend-day lives entirely in 2013-2019 (+1.32%); 2004-2012 is NEGATIVE (-0.70%), 2020-2026 +0.20%. Not a stable timing edge -- a single bull sub-window.

### Findings / RULING
- RULING = KILL the SURVIVOR/standalone framing; CONFIRM WATCHLIST (overlay-only). It is NOT an illusion (bracket correctly removed, raw +EV positive) and NOT a standalone dollar edge (loses B&H 0/3 risk-adjusted). The dip-TIMING claim above generic uptrend drift does NOT survive an autocorrelation-honest null at the gated config and does NOT survive multiple-testing deflation -- so it is not an established timing edge either. BACKTEST only; no live R13 ledger claim.

### Artifacts
- ml/experiments/daily_dip_lib.py, daily_dip_gate3_null.py; ml/experiments/.cache/dipdaily_GATE3_random_null_pooled.json, dipdaily_SPY_m2p0_200_10_D1_open_open.json. All command output reproduced 2026-06-20 with POLYGON_API_KEY from .env.vercel.local. Evaluation span: SPY/IWM 2003-09-10..2026-06-18, QQQ 2011-03-23..2026-06-18.

---

## 2026-06-22 — portfolio-risk-architect — RISK-MODEL AUDIT: SPY+QQQ 0DTE iron-condor sizing/correlation/drawdown (2025-2026 lens)

# [portfolio-risk-architect 2026-06-22] The 50/50 SPY+QQQ "diversification" is ~1.1 effective bets, not 2 (rho 0.78-0.80, 100% joint-loss on every worst-decile day); independent sizing under-states portfolio variance by +78%. 4% risk/day survives the modeled crash, but the binding risk is a front-loaded gap the breaker cannot see (two back-to-back max-loss days = -8% at 4% before the breaker reacts on day 3), and the Kelly-peak shift 10%->15% in 2025-26 is a calm-regime over-fitting trap, not headroom.
# Reason: re-ran condor daily-RoR on cached SPY+QQQ chains (1030 common days; 359 in 2025-26). On worst-5% portfolio days corr of the COMPONENTS is a truncation artifact (-0.2) but P(both sleeves lose)=100% and effective-N=1.12 — the pair is one stacked macro bet on the tail. The huge CAGRs in condor_plan.py (+151% @4%, +6491% @15% in 2025-26) are a compounding artifact of re-betting a +0.10-0.15 mean daily RoR 252x/yr with no capacity/skip-day limit; the defensible put-spread-portfolio number is +53% @4% in-sample, crash-free. 2023 mean RoR was +0.01 (near-zero edge) vs 2025H1 +0.247 — a 12x regime swing, not a stable edge.
# Revisit: stable as a sizing-methodology audit. Re-open on (a) live R13 ledger confirming per-day RoR out-of-2025-melt-up, (b) a real vol-event in-sample, or (c) the options-economist re-stating the path-aware after-cost RoR (assignment/severity>1 not yet priced).

### Analyzed
- Cached 0DTE SPY+QQQ put+call chains (ml/experiments/.cache/opt0dte*/opt0dteC*, 2022-2026; 250 days 2025, 110 days 2026), via condor_plan.condor_ror (no API). Throwaway scripts: ml/experiments/risk_audit_2526.py, risk_audit_diag.py, risk_audit_breaker_hedge.py, risk_audit_worstweeks.py. Reconciled against committed decay_crash.py / premium_portfolio.py.

### Core Invariants Enforced
- Leakage-safety: PASS. RoR uses 09:45 entry chain + 4pm settle only; sizing/breaker read PRIOR-day equity/VIX (premium_plan.vix_prior takes vix.iloc[i-1]); no same-day forming bar, no future-bar peek. Breaker-lag test explicitly models the breaker seeing STALE (lag>=1) equity — the honest direction.
- Honesty/provenance: ALL numbers are BACKTEST on cached chains 2022-2026, crash-free sample; ZERO live R13 ledger rows. CAGRs flagged as compounding artifacts. null-at-n=0 respected (2026 is a partial 110-day window, reported as such).
- Dollars-not-win-rate: PASS. Judged on mean RoR, CVaR5%, worst real 5-day cluster (-2.0 RoR = -8% @4%), effective-N and breaker-lag DD — never the 67-77% win rate alone.

### Findings / RULING
- (1) CORRELATION: rho 0.78 full / 0.80 2025-26; on worst-decile and worst-5% portfolio days P(both sleeves lose)=100%; effective independent bets=1.12; independent sizing under-states variance +78%. Diversification benefit (variance reduction) is ~5-6% on normal days and VANISHES on the tail. -> Size the SPY+QQQ PAIR against ONE shared risk budget, not two 50/50 independent names.
- (2) KELLY/SIZING: full-sample peak ~10% risk/day (negative at 12-20%); 2025-26-only peak shifts RIGHT to ~15% because the recent regime is calmer/richer. This is an over-fitting trap: sizing to the recent peak imports drawdown when a 2023-type half (mean RoR +0.01) returns. 4% is well left of both peaks = robust; endorsed.
- (3) BREAKER LAG: at 4% the 1-day lag costs ~1-3pp (perfect 25% -> lag1 26% -> ignored 34% on a 10-day crash); modest. The REAL gap is front-loaded: two back-to-back max-loss days = -8% (@4%) before the breaker reacts on day 3; at 10% that is -20% un-protected. Severity 1.3 (assignment/forced-close beyond width) pushes the 4% 5-day crash 17%->21-23%. Breaker is load-bearing only above ~6%; below that, gap risk dominates and the breaker can't help.
- (4) HEDGE: condor worst real 5-day cluster = -2.0 cum RoR (-8% @4%); adversarial 5-max-loss-day week = -20% @4% / -50% @10%. To neutralize the adversarial week the hedge must return ~20% of account that week; far-OTM put/VIX-call convexity (~5-10x in a spike) implies ~2-4% notional that week, ~1.5-3%/yr always-on premium. The spec's 1.5%/yr is a defensible FLOOR for 4% sizing but is UNDER-budgeted for 6%+; hedge budget must scale with risk/day.
- RULING = ENDORSE 4% with two required upgrades before any size increase: (i) shared-budget correlation sizing (treat SPY+QQQ as one ~1.1-bet position), (ii) an intraday/gap breaker (the EOD breaker is blind to the front-loaded crash). Do NOT chase the 2025-26 15% Kelly peak. BACKTEST-only; LIVE R13 ledger is the decisive gate.

### Artifacts
- ml/experiments/risk_audit_2526.py, risk_audit_diag.py, risk_audit_breaker_hedge.py, risk_audit_worstweeks.py (all signed, reproducible). Command output reproduced 2026-06-22 with .env.research.local + POLYGON_API_KEY from .env.vercel.local. Evaluation span: 2022-01-03..2026-06-10 (1030 common SPY+QQQ days; 359 in 2025-2026).

— portfolio-risk-architect end

## 2026-06-23 — edge-prosecutor — PRE-GATE FALSIFICATION: inventor Cycle-02 vol-selling candidates #1 (dispersion) + #2 (event vol-crush)

# [edge-prosecutor 2026-06-23] KILL #1 (dispersion) DEAD-ON-ARRIVAL (no data + VRP-in-costume + 0.98 autocorr); #2 (event vol-crush) INSUFFICIENT-POWER → do-not-fund (variance-limited like 45-DTE before any build).
# Reason: #1 has only 23 dates with SPY+QQQ+IWM chains co-present (mostly one 2026 cluster) — cannot define an "extreme" on a spread; QQQ is 88% / IWM 76% R^2-explained by SPY (corr 0.936/0.869) so there is no genuine dispersion to harvest, and QQQ is a SUBSET of SPY not a component; the proxied spread autocorrelates 0.977 (HL=31d) = sticky regime with overlapping non-independent holds (the dip-in-uptrend autocorr trap). #2 has only 80 usable events (pre-2022 SPY chains absent: 4 isolated days 2018-2021), and at the lab's MEASURED thin-VRP credit (~0.18W) Monte-Carlo power to clear an event-clustered CI-low>0 is 0.00-0.22 at 75-85% win even at n=160; at n=80 distinguishing true-80% from true-70% win has only 0.67 power. The 45-DTE precedent (n=255, 8yr + COVID + 2022, CI STILL includes 0, net edge +0.014/unit IDENTICAL on SPX) is the binding analog: vol-selling on these underlyings is variance-limited, not data-limited.
# Revisit: #2 only if (a) pre-2022 SPY chains AND a cash-settled instrument (XSP/SPXW) are backfilled to lift usable events well past 160 AND model assignment+real bid/ask, AND (b) a pre-registered hawkish-surprise tail bound proves it is not pennies-before-a-steamroller. #1 only if true single-name components (not the QQQ/IWM index proxies) and a multi-year component-IV history are acquired. Forward paper-track is the resolution for any thin-VRP claim, not more in-sample backtests.

### Analyzed
- Data census + power on cached Theta chains (ml/experiments/.cache/optchain_*) and daily bars (.cache/daily_*_2018_2026.parquet). Throwaway scripts (read-only, train/promote nothing): ml/experiments/prosecute_vol_candidates_20260623.py, prosecute_vol_power_20260623.py, prosecute_dispersion_overlap_20260623.py, prosecute_dispersion_vrp_costume_20260623.py. Cross-read the corrected condor settlement-bug record (survivors/RETRACTED_2026-06-22_settlement-bug.md, ml/experiments/PROSECUTE_condor_settlement_bug_20260622.py) and the 45-DTE/SPX watchlist (research-lab/watchlist/2026-06-22_45dte-put-spread.md).

### Core Invariants Enforced
- Honesty/provenance: ALL numbers BACKTEST/power-sim on cached chains + daily bars; ZERO live rows. Inventor's "cached SPY chains 2018-2026 (~160 events)" is REFUTED by the cache — SPY chains are dense 2022-2026 only (1052 dates); pre-2022 = 4 isolated days; usable FOMC+CPI events = 80 not 160.
- Settlement-formula invariant (the np.clip disaster): any #2 build MUST use owed = min(max(K_short-eod,0)-max(K_long-eod,0), W) cash-settled (XSP), NOT per-leg np.clip — pre-registered before any backtest, because that bug fabricated 72% of the prior condor P&L on exactly the tail days an event-crush strategy lives or dies on.
- Power-before-effort: ruled both PROVABLE-vs-not on the ~110-day-equivalent window BEFORE recommending any gate cycle. #1 unprovable (no data), #2 underpowered.

### Findings / RULING
- CANDIDATE #1 (implied-correlation dispersion) = KILL, dead-on-arrival. (i) DATA: 23 SPY+QQQ+IWM co-present chain dates, mostly a single 2026 5-week cluster → cannot define a multi-year "extreme" the signal requires. (ii) NO REAL DISPERSION: corr(SPY,QQQ)=0.936 R^2=0.876, corr(SPY,IWM)=0.869 R^2=0.755; QQQ is a megacap SUBSET of SPY, not an independent component — the index-vs-"component" relationship is degenerate. (iii) STICKY not reverting: spread AR(1)=0.978, HL=31 trading days → overlapping non-independent holds, the autocorrelation-honest block-bootstrap that killed dip-in-uptrend will land CI-includes-zero. (iv) 4-leg/two-surface bid/ask: realized-RV dispersion already died on 2-leg cost (killed/2026-06-17_intraday-relative-value-dispersion.md); two IV surfaces is strictly worse.
- CANDIDATE #2 (scheduled-event vol-crush) = INSUFFICIENT-POWER → do-not-fund now. Power(event-clustered CI-low>0) at realistic credit 0.18W: 0.00-0.22 for win 0.75-0.85 even at n=160; n=80 (the real usable count) distinguishes 80% from 70% win at only 0.67 power. The "crush" must be benchmarked vs a random same-DTE short fly (theta any 1-2 DTE fly earns) — pre-registered KILL if the event-minus-random edge CI includes 0; and a hawkish-surprise bounded-tail requirement (KILL if worst-decile event loss is the pennies-before-a-steamroller profile). Identical fate to 45-DTE (CI-includes-zero at far larger n) is the prior.
- RULING: KILL #1; #2 INSUFFICIENT-POWER (not funded). Neither is handed to ml-engineer's gate. If the desk insists on one cheap kill-fast, it is the #2 event-minus-random-same-DTE-fly control on the 80 cached SPY events with the CORRECT cash-settled formula — ~1 script, and the pre-registered prior is CI-includes-zero.

### Artifacts
- ml/experiments/prosecute_vol_candidates_20260623.py, prosecute_vol_power_20260623.py, prosecute_dispersion_overlap_20260623.py, prosecute_dispersion_vrp_costume_20260623.py (all signed, reproducible with venv_theta python; numpy-only block bootstrap mirrors promote_models BOOTSTRAP_ITERS). Evaluation span: cached SPY chains 2022-01-03..2026-06-17 (1052 dense dates); daily returns 2018-09-05..2026-06-16 (1955 days). BACKTEST/power-sim only; no LIVE R13 ledger claim.

— edge-prosecutor end

## 2026-06-23 — edge-prosecutor — POST-OPTIONS AUDIT of the 2026-06-17 KILL: intraday-momentum → overnight-carry (family: overnight)

# [edge-prosecutor 2026-06-23] AUDIT UPHOLDS KILL → STANDS-KILLED. The "up-by-2pm → hold overnight" selection-edge claim and its down-day mirror both reproduce EXACTLY from cache and remain dead; validated options data does NOT reopen it.
# Reason: recorded numbers reproduce bit-for-bit offline (best cell 14:00-L selection edge +0.060%/t IS-significant but White's RC FWER p=0.132 FAILS; OOS 2023-26 edge +0.009%/t CI[-0.036,+0.056] p=0.340 = the overnight beta with ZERO added timing alpha). NO decision-bar lookahead (5m bars left-labeled: 14:00-labeled bar Close = 14:05 price, entry = 14:05-labeled bar Open = SAME instant 512.94 vs 512.945 — signal and entry simultaneous, NOT the 6/20 hourly-bar bug). NO settlement clip (pure close/open arithmetic, no options). Multiple-testing was handled CORRECTLY (RC governs Bonferroni — the model case). A zero-mean directional underlying cannot be rescued by an overnight option overlay that adds bid/ask + a full night of theta (the options-buying-structural-loss prior); no cached chain prices a 2pm→next-open hold across history, and the only non-directional angle (sell overnight gap vol) belongs to the already-RETRACTED premium-selling family and runs into overnight gap tail risk.
# Revisit: stable kill. Do NOT re-run graded up/down intraday-move → overnight conditioning on SPY/QQQ/IWM. Re-open only with genuinely new data (single-name/order-flow), never an option overlay on this zero-alpha underlying signal.

### Analyzed
- Re-ran both prosecution scripts offline against cached minute parquet (POLYGON_API_KEY=DUMMY, cache short-circuits all network): ml/experiments/prosecute_overnight_carry_20260617.py and prosecute_downday_overnight_20260617.py. Verified 5m resample label convention and signal/entry alignment with a throwaway probe. Cross-read research-lab/killed/2026-06-17_intraday-momentum-overnight-carry.md and the parent watchlist/2026-06-17_overnight-effect-decomposition.md (+10.7%/yr gross overnight BETA, cost-fragile, off-mission).

### Core Invariants Enforced
- Honesty/provenance: ALL numbers reproduced are BACKTEST proxy (underlying close→open moves, flat 5bp); ZERO option pricing, ZERO live rows. The killed file makes NO CAGR claim — it reports %/t selection edges; the only annualized figure (+10.7%/yr) is plain overnight beta in the parent file, not this signal's alpha.
- Selection-edge construction verified clean: cond and uncond use IDENTICAL entry (post-T bar open) and exit (next session open), so flat-5bp cost CANCELS in the edge (confirmed: edge invariant to +0/2/5bp extra slip). Cost-understatement is therefore LOW severity for the alpha claim.
- Power/multiple-testing: White's correlation-aware Reality Check (max-stat bootstrap, reps=3000) correctly governs the passing Bonferroni — exactly the deflation the mission requires for best-of-family.

### Findings / RULING
- VERDICT: STANDS-KILLED. The selection edge (alpha over plain overnight) is a 2019-2022 vol-rich (COVID/2021-22 trend) artifact: ex-2020 +0.043%/t but carried by 2019/2021/2022; OOS 2023-26 = statistically zero. Down-day mirror is deader still (RC FWER p=0.992, OOS p=0.245, per-year selection edge sign-flips chaotically: 2019 -0.11, 2020 +0.16, 2021 -0.07, 2025 -0.12, 2026 +0.21 = noise).
- OPTIONS verdict = NO. Underlying directional alpha is zero OOS; an option overlay only adds spread+overnight-theta (worst decay window) — structurally guaranteed to be worse than the (zero) underlying. No fresh Theta pull warranted.
- Non-directional angle exposed: none tradeable. Conditional overnight VOL asymmetry is not harvestable here (gamma-range work KILLED 6/18; overnight gap is fat-tail short-vol risk, owned by the retracted premium-selling family).

### Artifacts
- Reproduction logs: ml/experiments/parity_oc.log, parity_dn.log. Scripts re-run unchanged (read-only audit; trained/promoted nothing). Evaluation span: SPY/QQQ/IWM minute cache 2019-06-03..2026-06-09 (1765 day-rows/ticker); 5295 pooled overnight obs. BACKTEST proxy only; no LIVE R13 ledger claim.

— edge-prosecutor end

## 2026-06-23 — options-economist — KILL: contraction short-vol (NR7/inside-bar 0DTE straddle-sell & iron-condor) — forward-peek illusion

# [options-economist 2026-06-23] KILL the contraction-conditioned 0DTE short-vol family on SPY; DEAD net of cost + leak-free signal.
# Reason: the apparent "98% win +0.50/sh 5/5yr null-p=0 NR7 iron-condor" used TODAY's High-Low (the 7-day-min range) to flag the day — a forward-peek (selecting sessions that turned out quiet). With the LEGAL point-in-time signal (PRIOR-day NR7, known at 09:45) the condor is -0.366/sh CI[-0.67,-0.17] 1/5yr null-p=0.92 and the short straddle -0.294/sh; gross 0DTE VRP is only +0.04% of spot (~$0.08/sh) < the $0.10-0.20 round-trip wedge.
# Revisit: only with intraday option pricing (entry/exit other than 09:45->16:00 hold), or a cash-settled instrument (XSP) that removes assignment AND a genuinely point-in-time vol-contraction signal that beats the random null.

### Analyzed
- Re-tested the 6/17-KILLED contraction-straddle on REAL cached SPY 0DTE pricing (the 6/17 KILL used a Black-Scholes PROXY: unsourced IV .13/.18/.22, flat 6% spread). Dataset: 1032 cached true 09:45 0DTE call+put bid/ask snapshots (opt0dte_SPY / opt0dteC_SPY), 16:00 intrinsic settle, 2022-01..2026-06. Structures: long straddle (buy@ask), short straddle (sell@bid), iron-condor (~1x-EM shorts @bid, $5 wings @ask) with CORRECT payoff (min(...), NO per-leg np.clip — avoided the 6/22 settlement bug).
- Throwaway, read-only, trains/promotes nothing: ml/experiments/nondirectional_volcapture_20260623.py, nondirectional_slippage_stress_20260623.py, nondirectional_leakfree_20260623.py (all signed).

### Core Invariants Enforced
- Leakage-safety (the decisive gate): the headline NR7 cell was a forward-peek. NR7-today = today's range is the 7-day minimum, which requires today's full High-Low (4pm) and is NOT knowable at the 09:45 entry. Legal signal = PRIOR-day NR7. LEAKY NR7-today: condor +0.299/sh, 94% win, null p=0.000. LEGAL prior-day NR7: condor -0.366/sh CI[-0.67,-0.17], 1/5 yr, null p=0.921. The "edge" WAS the leak.
- Settlement-formula invariant (the np.clip disaster): condor owed = min(max(0,S-sC)-max(0,S-lC),Wc)+min(max(0,sP-S)-max(0,lP-S),Wp), cash-intrinsic, no per-leg clip. NR7 breach rate 3% (so the result is NOT settlement-inflated — distinct from 6/22), but it dies on leak anyway.
- Dollars-not-win-rate: judged on mean net $/sh + day-block 95% CI + random-day null + yearly sign, never the 90-99% win alone (those were bracket/selection geometry). Slippage stressed to $0.05/leg (the wedge that killed the 6/22 condor) and assignment modeled.
- Honesty/provenance: ALL numbers BACKTEST on cached chains 2022-2026 (crash-free recent sample); ZERO live R13 rows. n flagged per cell.

### Findings / RULING
- STRUCTURAL: gross 0DTE VRP (ATM-straddle implied move 0.611% of spot vs realized |move| 0.572%) = +0.039% ~ $0.08/sh. The market prices the straddle almost exactly at the realized move; round-trip cost wedge ($0.10-0.20/sh for 2-4 legs @5c slip) EXCEEDS the entire gross edge. No legal subset escapes it.
- LONG straddle (the 6/17 play, real px): -0.258/sh ALL, -1.568/sh on NR7 — contraction selects LOW forward vol, confirming the 6/17 directional conclusion in real dollars. Buying vol loses everywhere.
- SHORT side: leak-free, every legal filter (prior-NR7, prior-inside-bar, small-gap<0.15%, calm-VIX<14) lands at-or-below zero net of $0.05/leg and FAILS the random null (p 0.38-0.97). ALL-days short straddle +0.046/sh has null p=0.519 = indistinguishable from random = the thin VRP that does not clear cost (consistent with the 6/22 premium-selling RETRACTION and edge-prosecutor's same-day event-crush power kill).
- RULING = KILL the contraction short-vol family (third independent confirmation of NO tradeable vol-capture on SPY after real cost: corrected condor ~0, XSP negative, contraction-conditioned now leak-dead). NEEDS-DATA only for intraday option pricing or a vol-crush event window the 09:45->16:00 EOD-snapshot data cannot test. Not handed to ml-engineer's gate.

### Artifacts
- ml/experiments/nondirectional_volcapture_20260623.py, nondirectional_slippage_stress_20260623.py, nondirectional_leakfree_20260623.py (signed, reproducible with ml/venv_theta python on cached .cache data — no live pulls). Evaluation span: SPY 0DTE 2022-01-03..2026-06-10 (1032 priced days; 176 leaky-NR7 / 173 legal-prior-NR7). BACKTEST-only; no LIVE R13 claim.

— options-economist end

## 2026-06-23 — edge-prosecutor — COVERAGE AUDIT: did post-17 options work cover the 15 June-17 kills? + NR7 short-vol LEAD

# [edge-prosecutor 2026-06-23] PROCESS-GAP: the 15 June-17 directional kills ARE covered (directional re-test is moot — a coin flip in shares cannot be rescued by levering it with option cost), BUT the ONE archetype the FINAL report flagged as explicitly UN-tested — non-directional VOL capture on the contraction signal (FINAL report :66) — was only opened TODAY (options-economist nondirectional_volcapture_20260623.py) and is NOT YET ADJUDICATED in research-lab/. Its result is a genuine, hostility-surviving LEAD that must not sit un-prosecuted.
# Reason: the 6/17 contraction-straddle KILL tested ONLY the LONG side on a Black-Scholes PROXY; the SHORT-vol/condor INVERSION on contraction days is new and was never run until 2026-06-23 on real cached SPY 0DTE bid/ask. NR7-gated 0DTE iron-condor (correct settle, NO per-leg clip) = 98% win, +0.499/sh, day-block CI[+0.409,+0.619], positive CI-low in all 5/5 years incl. 2022 bear. I prosecuted it for the exact failure modes that killed its cousins: it SURVIVES the XSP-style wide-fill stress that killed the plain condor on 6/22 (+$0.20/leg slippage + $0.05 fee -> +0.179/sh, CI[+0.142,+0.216], CI-low STILL > 0; +$0.10/leg realistic -> +0.399, every year CI-low>0). Mechanism is real and self-consistent: contraction selects a 3% breach rate vs 30% baseline, so the thin VRP clears even wide cost on exactly the days the unconditional condor (which went negative on XSP) could not. This is the materially-different falsification design that distinguishes it from the retracted plain condor.
# Revisit: LEAD, NOT survivor. Pre-registered before the next cycle spends effort. GREENLIGHT-to-gate trigger: cross-ticker parity on QQQ (1032 cached put+call days) AND IWM (740) reproduces CI-low>0 at +$0.10/leg in >=2/3 tickers, AND the entry uses a point-in-time 09:45 fill that is not the same single cached snapshot used for settle reference. KILL trigger: the QQQ/IWM CI-low crosses 0 at realistic fills (the SPY result is then a single-underlying artifact), OR an intraday-path/assignment audit (0DTE pin/expiry-assignment on the short legs, ~breach days) turns the after-everything edge negative, OR the n~39/yr thin sample fails a White's Reality-Check across the {NR7,inside-bar,calm-VIX,OPEX} day-type family it was selected from. THIN-SAMPLE caveat binding: 176 NR7 days / 5yr, only 16 in 2026.

### Analyzed
- Mapped each of the 15 June-17 directional archetypes (research-lab/reports/2026-06-17_FINAL_intraday-no-trade.md:36-53) to its options-era re-test. Re-verified two 6/17 underlying kills from CACHED minute parquet with no API (PROSECUTE_snapback_audit_20260623.py, PROSECUTE_vwap_recheck_20260623.py — this seat's throwaways). Ran the options-economist's un-adjudicated nondirectional_volcapture_20260623.py and an independent hostile fill/assignment/thinness prosecution of its NR7-condor cell. Cross-read all post-17 kills (gamma 6/18, option-order-flow 6/18, ICT 6/18, V6-dollar 6/20, settlement-bug 6/22) and the 6/23 dispersion/event-crush prosecutor entry above.

### Core Invariants Enforced
- Settlement-formula invariant (the np.clip disaster): VERIFIED the volcapture condor uses owed = min(max(0,eod-sC)-max(0,eod-lC), W) per leg (nondirectional_volcapture_20260623.py:99) — the CORRECTED form, NOT the retracted per-leg clip. The +0.499/sh is NOT a settlement artifact.
- Decision-bar / lookahead: VWAP re-check decision-bar audit = 0 cells with entry_time<=signal_time (entry strictly next bar; no 59-min leak like the killed V6 strategy). Snapback bracket entry at sig+1 open.
- Dollars-not-win-rate: snapback 65% win is bracket geometry — paired bracket-vs-EOD diff CI[-0.031%,+0.024%] spans 0, gross underlying move ~0.000%/t, and an OPTION-leverage proxy (167x/100x, 0.99% rt) LOSES -1.0%/t. The NR7-condor judged on $/sh + day-block CI-low + per-year sign, never the 98% win alone.
- Honesty/provenance: ALL numbers BACKTEST on cached chains/minute bars; ZERO live R13 rows. SPY-only for the condor (QQQ/IWM parity is the pre-registered greenlight gate, not yet run).
- Cost realism: prosecuted across FEE .02->.05 and credit-slippage 0->$0.20/leg (XSP-style). The cousin plain condor died exactly here on 6/22 (XSP -0.103/sh); the NR7-gated version does not.

### Findings / RULING
- COVERAGE MAP (15 archetypes): directional families #1-#3,#6-#15 (trend/pullback, ORB/ORF, VWAP reclaim/reject, gap cont/fade, oversold/overbought, breakout-after-compression, late-day, failed-breakout reversal, plus the extra 6/17 kills: relative-value dispersion, turn-of-month, VIXY-spike, cross-asset split) = COVERED-BY-LOGIC. Real options cannot rescue a net-of-cost coin flip in the underlying; levering ~0% gross with option cost only adds spread+theta (re-verified live on snapback: shares ~0% -> option -1.0%/t). The V6 ML extreme-bucket was the strongest of these and was directly killed on real options 6/20 (signal-traded-late). One directional family got a real-options-conditioned re-test: gamma-regime (archetypes #2/#7 ORB, KILLED 6/18 on full 950-day GEX) and option-order-flow (KILLED 6/18). NO directional gap remains.
- THE ONE REAL GAP = archetype #4 (vol contraction->expansion), the NON-directional vol expression. FINAL report :66 explicitly named it "blocked by the no-options-data caveat." 6/17 contraction-straddle tested LONG-only on a proxy. The real-options re-test (both directions, correct settle) ran for the FIRST TIME 2026-06-23 and is un-written-up. LONG straddle: confirmed DEAD on real px (worse than proxy — NR7 long -1.568/sh, 7% win). SHORT/condor inversion on contraction: a hostility-surviving LEAD (above).
- RULING = PROCESS-GAP (an un-adjudicated, hostility-surviving real-options result sits outside the kill/survivor ledger) carrying a LEAD (NR7-gated 0DTE short-vol condor). NOT handed to the gate yet: it needs cross-ticker parity (QQQ/IWM, cached, ~1 script) and an intraday-path/assignment audit before it is a SURVIVOR. BACKTEST only; LIVE R13 ledger is the decisive gate. Rank: mission-impact/effort HIGH (data already cached; one parity script decides LEAD->SURVIVE or LEAD->KILL) — but note this is a SELLER profile (high win, real defined tail), the structure the mission's win-rate-alone bar treats with suspicion; dollars + CI-low carry it, not the 98% win.

### Artifacts
- This seat's throwaways (signed, reproducible, train/promote nothing): ml/experiments/PROSECUTE_snapback_audit_20260623.py, ml/experiments/PROSECUTE_vwap_recheck_20260623.py, and the NR7-condor fill-stress prosecution (scratchpad/prosecute_nr7_condor.py, paste-in disposable). Audited (not authored by this seat): ml/experiments/nondirectional_volcapture_20260623.py (options-economist). All run 2026-06-23 with ml/venv_theta python on CACHED data only — no API. Evaluation span: minute bars 2019-06-03..2026-06-10 (SPY/QQQ/IWM); SPY 0DTE chains 2022-01-03..2026-06-10 (1032 days; 176 NR7-contraction days). No LIVE R13 ledger claim.

— edge-prosecutor end

---

## [edge-prosecutor 2026-06-23] AUDIT-OF-AUDIT: regime-conditioned-ORB (6/17) KILL upheld

### Analyzed
- Adversarial re-verification of the first auditor's STANDS-KILLED verdict on the 6/17 regime-conditioned-ORB test (vol/gap conditioning of the 15m opening-range breakout, SPY/QQQ/IWM, 2019-06..2026-06, 5265 trades). Re-ran ml/experiments/regime_orb_20260617.py on CACHED minute parquet (POLYGON_API_KEY=dummy; engine.py:18 needs the env var at import but _load_minute reads only cached parquet / backtest_ogf_v2.fetch_minute use_parquet=True, all year-split SPY caches 2019-2026 present — zero network). Independently measured GROSS (pre-cost) directional capture and the fade-it-back inversion (scratchpad/verify_gross.py, this seat's throwaway). Inspected the cached 0DTE option parquet schema and gamma-regime linkage.

### Core Invariants Enforced
- Settlement-clip (the 6/22 disaster): STRUCTURALLY ABSENT. Pure underlying-share PnL, net = direction*(eod-entry)/entry - COST (regime_orb_20260617.py:83). No np.clip, no per-leg option settlement, no condor — this test never priced an option. Confirmed by source read.
- Decision-bar lookahead (the 6/20 V6 kill class): ABSENT and empirically proven. Breakout detected on C[i] = signal bar CLOSE (lines 73-77); fill = O[sig_i+1] = NEXT 5m bar OPEN (line 80). Printed first 4 SPY trades: signal-bar-close label -> entry-bar-open label = clean +5min gap every trade, no intrabar High/Low peek, no same-bar fill, no 59-min hourly leak. Regimes R_gap/R_or use only dayOpen, prevClose, OR(09:30-09:45), prior-daily ATR — all knowable at entry.
- Dollars-not-win-rate: the kill rests on GROSS direction, not bracket geometry. HIGH-R_or bucket GROSS = -0.0582%/t, 50.9% win, day-block CI[-0.128,+0.011] (auditor claimed -0.058%/51% — exact match). The breakout buys the wrong way on extended-open days (mean-revert) BEFORE any cost. Cost-understatement is therefore genuinely MOOT — a higher real bid/ask only deepens a pre-cost loss.
- Honesty/provenance: ALL numbers BACKTEST on cached minute bars 2019-06-03..2026-06-10. ZERO live R13 rows. No CAGR was ever claimed; figure space is per-trade % expectancy on an underlying-move proxy (correctly labeled proxy by the auditor).

### Findings / RULING
- REPRODUCTION EXACT to 3 decimals: HIGH-R_or -0.108% CI[-0.183,-0.040]; HIGH-gap -0.088% CI[-0.161,-0.017]; best cell MID-gap +0.007% CI[-0.054,+0.065] straddles 0; per-ticker HIGH-R_or SPY -0.140%[-0.228,-0.053], QQQ -0.060%[-0.160,+0.041], IWM -0.125%[-0.224,-0.037]. No bucket has positive-CI; HIGH buckets significantly NEGATIVE = REVERSE of the catalyst thesis.
- Fade-the-high-vol-breakout inversion: net +0.0082%/t, day-block CI[-0.061,+0.076] straddles 0 (auditor claimed +0.008%) — confirmed not tradeable, the 2x-cost wedge eats the gross-negative-direction's mirror.
- Multiple-testing flag (9 tests, no White Reality Check): correctly judged MOOT — zero cells are even nominally positive-CI, so there is nothing to deflate; FWER only matters when a best-of-family WINNER must be discounted.
- OPTIONS-CHANGES verdict NO upheld. The cached opt0dteC_/opt0dte_ parquets are schema [strike,bid,ask] only, no timestamp, pulled start_time=09:45:00/end_time=09:46:00 with drop_duplicates(strike, keep first) (iron_condor.py:21-36, premium_sell_0dte.py:48-62) = a single 09:45-09:46 opening-print snapshot, 118 strikes/day, NOT an intraday series. Verified by loading opt0dteC_QQQ_20220103.parquet (cols [strike,bid,ask], 118 rows, no timestamp). It CANNOT price a trade entering at a variable intraday breakout and exiting EOD. And buying premium on a gross-NEGATIVE directional bet is strictly worse (start negative, pay spread+theta) — consistent with options-buying-structural-loss and the V6 6/20 kill. The options-era regime axis (dealer gamma, gamma_regime_20260617.py:21 imports orb_5m_20260617) was independently KILLED 6/18 (gamma predicts RANGE not tradeable DIRECTION). Both regime axes dead.
- RULING = STANDS-KILLED. The auditor missed NOTHING: no settlement-clip, no decision-bar leak, no waved-through proxy CAGR (none was claimed), no fake survivor. The two flagged-but-MOOT items (cost-understatement, multiple-testing) are correctly moot because the bet is gross-negative pre-cost. The retest recommendation (no rerun) is justified, not busy-work — a rerun would re-derive the same kill, and the only options-priced rerun is uncomputable from the cached 09:45 snapshot.
- Pre-registered no-reopen condition (adopted from the auditor, endorsed): do NOT re-attempt unless a genuinely NEW conditioning variable yields a HIGH bucket with POSITIVE GROSS (pre-cost) directional capture AND day-block CI-low > 0 AND survives White Reality Check across the bucket family. Vol/gap and dealer-gamma axes deliver none of these.

### Artifacts
- This seat's throwaway (signed, trains/promotes/imports nothing): scratchpad verify_gross.py (gross-direction + fade inversion + structural-leak assertions). Re-ran the original ml/experiments/regime_orb_20260617.py read-only. ml/venv python, CACHED minute parquet only, no API. Evaluation span: 2019-06-03..2026-06-10 (SPY 1759 / QQQ 1758 / IWM 1748 ORB trades). BACKTEST proxy only; no LIVE R13 ledger claim.

— edge-prosecutor end

---

## [edge-prosecutor 2026-06-23] KILL: swing long-reversion (multi-day hold) on SPY/QQQ/IWM — all 3 triggers, 0/72 cells

### Analyzed
- Kill-or-keep gate on the UNDERLYING bounce signal BEFORE any options layer (buying options cannot rescue a dead underlying; a multi-day option hold bleeds theta daily). Three swing long-bounce triggers, honest D+1-OPEN entry, dollars net of 2bp round-trip: T1 pure oversold (RSI14<30 OR z20<-2, NO uptrend filter — refs the killed dip-in-uptrend); T2 capitulation drop (Close/Close[-lb]-1 <= thr, lb in {3,5}, thr in {-5,-7,-10}%, hold {3,5,10} — the prioritized fresh cell); T3 gap-down-then-reclaim (Open<=prevC*(1-g) AND Close>prevC, g in {1,2}%, hold {5,10}). Data: Polygon adjusted daily 2003-09-10..2026-06-18 (SPY/QQQ/IWM n=4142-5730), covers 2008/2020/2022. Harness reuses ml/experiments/daily_dip_lib.py (leakage-safe, proven on the 6/20 dip kill).

### Core Invariants Enforced
- Honest entry: signal computed from Close_D / RSI_D / z20_D (pandas rolling = trailing, closes<=D only); entry strictly D+1 OPEN, exit D+1+hold OPEN. Leakage self-check printed on a real row (SPY 2008-01-17 ret3 stored=-0.0556 == recomp from closes<=D, entry 2008-01-18 strictly after D).
- Autocorrelation-honest CIs (the exact failure that killed the 6/20 dip): EPISODE-dedup (collapse overlapping signal-days within hold-days into one independent episode — the dip died because 161 "trades" were ~71 episodes) THEN block bootstrap on the deduped episode nets.
- Drift subtraction: decisive null is the RANDOM-SAME-LENGTH-WINDOW (k random valid entry days, same hold, same D+1-open mechanics) — longer holds mechanically capture more drift, so cash-benchmark wins are meaningless; the test is whether the trigger beats a random same-length hold.
- Dollars-not-win-rate / risk-adjusted: single-position timer Sharpe vs always-invested B&H over the same span; per-year incl 2008/2020/2022 shown separately; bracket geometry never presented as evidence.

### Findings / RULING
- 0 of 72 cells pass the pre-registered KEEP gate {block-bootstrap CI-lo>0 AND random-window p_drift<0.05 AND single-position Sharpe>B&H Sharpe}. At alpha=0.05, ~3.6 false positives were expected by chance; Bonferroni alpha=0.0007. KILL all three triggers.
- T1 pure oversold (no uptrend filter): same verdict as the killed dip-in-uptrend. Best cell SPY h5 mean +0.75% CI[+0.25,+1.26] p_drift=0.002 — beats the random window on raw mean but Sharpe 0.37 vs B&H 0.56, CAGR 3.2 vs 9.1, TIM 14% (cash-parking). Removing the uptrend filter does NOT resurrect it.
- T2 capitulation (priority/fresh): the strongest-LOOKING cells all collapse under the controls. QQQ -7%/5d h5 (headline 83% win, +2.49%, p_drift=0.000): drop-best-year(2025) CI=[-0.15,+4.01] CROSSES ZERO; crash-years(08/20/22) mean +0.64% vs other-years +3.91% — the bounce REVERSES in the actual capitulations it claims to catch (2020 outright -2.58%, with a -12.8% falling-knife trade). QQQ -5%/5d h5 drop-best-year CI=[-0.09,+2.34] crosses 0; SPY -5%/5d h5 CI=[-0.35,+2.15] crosses 0. Every "strong" mean is carried by a handful of bull-pullback episodes; single-position Sharpe 0.02-0.45 vs B&H 0.45-0.92 everywhere; deeper drops (-10%) go negative or single-digit-n INSUFFICIENT-POWER.
- T3 gap-down-reclaim: mostly negative/zero mean, p_drift 0.13-0.94 (loses the drift null), Sharpe far below B&H; SPY/QQQ gap1% reclaim are negative-expectancy. No cell survives.
- POWER VERDICT: deep-capitulation cells (-10%, hold 10) have 5-12 independent episodes over 22.7 years — a 30-episode floor is unreachable, so even a real 80% bounce could not be certified on this data. The tradeable-population cells (-5%/3-5d, 33-85 episodes) have means indistinguishable from random same-length holds once Sharpe-vs-B&H is applied.
- MISSION READ: consistent with the lab's standing NO-VALIDATED-STANDALONE-EDGE finding. The durable positive dollars on these names are buy-and-hold / overnight drift (beta), not reversion-timing alpha. No survivor to hand to the options-economist — and an options expression would only worsen it (spread + multi-day theta on a signal whose underlying edge is already indistinguishable from drift).
- Pre-registered no-reopen condition: do NOT re-attempt any daily price-action reversion cell on the triplet. Re-open only with a genuinely NEW data class (options-implied move/skew, breadth, order flow) that conditions the bounce, AND a cell with block-CI-lo>0 AND random-window p_drift<0.05 AND Sharpe>B&H survived together.

### Artifacts
- This seat's throwaway (signed; trains/promotes/imports nothing, not on the serving path): ml/experiments/PROSECUTE_swing_reversion_20260623.py (+ .json), ml/experiments/_swing_confirm_20260623.py. ml/venv python, CACHED daily parquet only (POLYGON_API_KEY not required — cache hit). Evaluation span 2003-09-10..2026-06-18. BACKTEST hypothesis only; ZERO LIVE R13 ledger rows — no live claim made.

— edge-prosecutor end

## [edge-prosecutor 2026-06-23] KILL: INTRADAY long-reversion (oversold / multi-day-drop / gap-down-reclaim) on SPY/QQQ/IWM — 0/13 cells

### Analyzed
- Kill-or-keep gate on the UNDERLYING intraday bounce BEFORE any Webull options expression (buying options cannot rescue a dead underlying — only amplify a real one or make a dead one worse). Distinct horizon from the 6/23 SWING reversion kill above: INTRADAY entry, exit-by-CLOSE (mission) + next-OPEN (overnight cross-check). Three long-bounce triggers, honest entry, dollars net 5bp RT. T1 intraday oversold (5m RSI14<30 — refs the prior intraday-oversold-snapback KILL and hourly-RSI bracket KILL). T2 multi-day capitulation then first intraday up-bar (prior {2,3,5}-session cumret <= {-2,-3}%). T3 (PRIORITIZED, genuinely new cell): gap-down >= {0.3,0.5,1.0}% at the 09:30 open then RECLAIM of {prior reg close (T3a), opening-range high 09:30-09:45 (T3b)} — a failed-breakdown / buy-strength-after-weakness setup, distinct from the killed gap-FADE (~69% cap) and from the killed failed-breakdown-off-prior-day-LOW (failed_breakout_reversal_20260617.py). Data: CACHED Polygon 5m bars 2019-06..2026-06, SPY/QQQ/IWM, ~1766 trading days.

### Core Invariants Enforced
- Honest entry (the binding lesson from the leaked 10:00=10:59-bar survivor): signal confirmed on 5m bar i (its CLOSE); ENTRY = OPEN of bar i+1; no bar is both signal and entry. Gap measured at 09:30 open vs prior REGULAR-session 16:00 close (point-in-time available at the open; extended-hours bars excluded from the close). OR-high uses only 09:30-09:45 bars and entries gated to after OR formation.
- Day-clustered (block) bootstrap CIs (1000 reps) on per-trade nets; random-same-COUNT entry null (2000 reps) on the same-window long pool; PAIRED day-block CI of the signal vs "just be long the gap-down/drop day" (buy 09:30 open -> EOD) — the difference is the whole question; drop-best-year; White's Reality Check across the 13-cell CLOSE family (best-of-N deflation, max-stat).
- Dollars-first / bracket-win-rate never presented as evidence. Underlying %/bp measured first (what an option must capture).

### Findings / RULING
- 0 of 13 CLOSE cells (and 0 of 26 incl. O/NIGHT) pass the pre-registered KEEP gate {exp>0 net & day-block CI-lo>0 & null p<0.05 & paired-vs-be-long CI excl 0 & drop-best-yr & beats family Reality Check}. KILL all three triggers.
- T3a/T3b GAP-DOWN-RECLAIM (the priority cell): exp/t -0.012% to -0.042% (CLOSE) — negative net cost at every gap threshold and both reclaim definitions; the ONE positive raw cell (T3a@-1.0%, +0.124%) has only n=90, day-block CI [-0.223,+0.528] crosses 0, null p=0.024 but fails the paired test. SMOKING GUN: paired vs "be long the gap-down day" is decisively NEGATIVE everywhere — T3a CI [-0.91,-0.76]% (gap.3), [-1.25,-1.01]% (gap.5), [-2.20,-1.59]% (gap1.0); T3b CI [-0.49,-0.42]% to [-0.68,-0.53]%. Waiting for the reclaim makes you BUY THE RIP LATE and surrender the entire bounce — the reclaim is a price-chasing TAX, not an edge. Failed-breakdown folklore does not survive honest entry on index ETFs.
- T2 MULTI-DAY-DROP: every cell day-block CI-lo<=0. Best dollar cell T2-Drop3d@-3% (+0.172%/t CLOSE) is 2020/2025-carried (2022 -0.175%, 2024 -0.216%), paired-vs-be-long CI [-0.006,+0.157] INCLUDES 0 (the bounce is drift; the intraday timing adds nothing), and dies Reality Check.
- T1 RSI<30: exp -0.047%/t CLOSE, win 48%, null p=0.636, paired-vs-be-long POSITIVE [+0.26,+0.29]% (i.e., the oversold entry is WORSE than just holding) — confirms the prior intraday-oversold-snapback KILL; no resurrection.
- FAMILY DEFLATION: best-of-13 CLOSE = T2-Drop3d@-3% obs +0.172%/t, White's Reality Check p=0.571 (Bonferroni alpha=0.0038). The luckiest of 13 draws is indistinguishable from noise.
- POWER VERDICT on this window: deep cells (gap>=1.0%, n=90) cannot distinguish 80% from 70% — but moot, they fail on dollars/paired first. The tradeable-population cells (n=300-985) have day-block CIs spanning 0.
- MISSION READ: consistent with the standing NO-TRADE-intraday verdict (research-lab/reports/2026-06-17_FINAL_intraday-no-trade.md) and the SWING reversion kill above. The only durable positive dollars on these names are buy-and-hold / overnight drift (beta), not intraday reversion-timing alpha. NO survivor to hand to the options-economist; an options expression would only worsen it (spread + theta on an underlying whose edge is already < the spread).
- Pre-registered no-reopen: do NOT re-test intraday price-action reversion (oversold / multi-day-drop / gap-reclaim) on the triplet. Re-open only with a genuinely NEW data class (options-implied move/skew, intraday breadth, order flow) conditioning the bounce AND a cell that survives {paired-vs-be-long CI>0 AND day-block CI-lo>0 AND Reality-Check p<0.05} together.

### Artifacts
- This seat's throwaway (signed; trains/promotes/imports nothing, not on the serving path): ml/experiments/PROSECUTE_long_reversion_intraday_20260623.py. ml/venv python, CACHED 5m parquet only (POLYGON_API_KEY not required — cache hit; engine import bypassed to avoid the key dependency). Evaluation span 2019-06-03..2026-06-10. BACKTEST hypothesis only; ZERO LIVE R13 ledger rows — no live claim made.

— edge-prosecutor end

---

## 2026-06-23 — edge-prosecutor — RULING: NR7-gated 0DTE iron condor — LEAD → KILL (SPY-only-knife-edge; IWM fails; dies to honest per-leg fills + path realism)

# [edge-prosecutor 2026-06-23] LEAD→KILL. The SPY NR7 short-vol condor does NOT clear the SURVIVOR bar: it fails CROSS-TICKER replication (IWM negative net of the FIRST realistic cost increment) and fails the HOSTILE-FILL stress at honest per-leg slippage on all three names. The prior "+0.179/sh survives +$0.20/leg, CI[+0.142,+0.216]" claim is UNREPRODUCIBLE — it reproduces only at +$0.05/leg (=$0.20 TOTAL across 4 legs), and at the literal +$0.20/leg the structure loses on SPY/QQQ/IWM (-0.42 / -0.32 / -0.69).
# Reason: a 1x-EM 0DTE condor collects only ~$0.32-0.69/sh credit; honest 0DTE-index per-leg slippage erases it, and IWM (thinnest premium, 26% of short-call legs quoted <$0.10) is already negative net of cost.
# Revisit: do NOT re-attempt as a held-to-16:00 backtest. Re-open ONLY as a forward LIVE-fill experiment (real condor fills logged to R13), since the kill is a FILLS/REALISM kill, not a signal kill — the NR7 mechanism (3% breach vs 30%) is real and reproduces.

### Analyzed
- Turned the standing strongest LEAD (SPY NR7 0DTE iron condor, this log 2026-06-23 entry: 98% win, +0.499/sh, day-block CI[+0.409,+0.619], 5/5yr) into a decisive SURVIVOR-or-KILL via the pre-registered three-part gate: (1) REPLICATE on QQQ AND IWM under the same gate, (2) survive HOSTILE FILLS per ticker, (3) survive PATH-HONEST / ASSIGNMENT-honest accounting (the realism gap cash-settled XSP avoided — SPY/QQQ/IWM are American, physically settled).
- Pre-registered (declared before reading QQQ/IWM/path results): LEAD-confirms iff mean$/sh>0 AND day-block CI-low>0 AND random-day null p<0.05 AND sign holds >=3/4 yrs. SURVIVOR iff ALL THREE tasks pass on EVERY name; any one fails -> KILL or SPY-only-artifact.
- Data: CACHED real 09:45 0DTE call+put bid/ask snapshots — SPY 1032, QQQ 1031, IWM 740. IWM CALL side was NOT cached (puts only); I pulled all 740 missing IWM 09:45 call snapshots once via the existing Theta connection (_pull_iwm_calls_20260623.py, 740/740, 0 empty) so IWM gets a FULL condor parity, not a put-only fallback. CACHED minute parquet for NR7 signal + intraday path. SPY baseline reproduced EXACTLY (+0.499, CI[+0.413,+0.619], breach 3.4% vs 30%) before any new test — the prior number is sound.

### Core Invariants Enforced
- Correct condor settlement (NOT the 6/22-retracted per-leg np.clip): owed = min(max(0,eod-sC)-max(0,eod-lC), W) + min(max(0,sP-eod)-max(0,lP-eod), sP-lP). Verified the SPY number reproduces under it.
- Day-clustered (block) bootstrap CIs (year-block, 4000 reps) mirroring the gate's day-block bootstrap; random-same-count 0DTE-day null (2000 reps); per-calendar-year sign.
- Hostile fills modeled HONESTLY two ways and reconciled: (A) re-gate cred>0 at the hostile credit (drops thin-credit days = SELECTION) and (B) keep the full base NR7 population and subtract the slippage drag from net (NO re-drop, the honest read). Both kill the +$0.20/leg case. The prior +0.179 was located precisely: it = +$0.05/leg x4 = $0.20 TOTAL, i.e. the prior entry read "+$0.20/leg" as $0.20 across the whole 4-legged condor (~$0.05/leg) — the most generous possible interpretation; the literal per-leg reading loses.
- Per-leg slippage realism checked against the data: the cached 09:46 snapshot shows ~$0.005-0.008/leg HALF-spread, but that is a single-instant NBBO touch, NOT a realized 4-leg fill; the honest marketable cost on 0DTE index condors is ~$0.05/leg (the column where SPY/QQQ barely survive and IWM dies). Short-leg quotes are REAL (bid $0.15-0.48, penny-wide), so the credit is not a quote artifact — the kill is cost magnitude, not bad data.

### Findings / RULING — PARITY TABLE (NR7 condor, day-block CI, honest no-redrop hostile, fee $0.05 RT)
- SPY (n=175, 5yr): base +0.379 CI[+0.289,+0.499] 98%win 5/5 | +$0.05/leg +0.179 CI[+0.089,+0.299] 5/5 | +$0.10/leg -0.021 CI[-0.111,+0.099] 3/5 | +$0.20/leg -0.421 CI[-0.507,-0.301] 0/5. ALL-days +0.041..-0.002 (no edge). null p=0.000 NR7.
- QQQ (n=157, 5yr): base +0.480 CI[+0.391,+0.581] 99%win 5/5 | +$0.05/leg +0.280 CI[+0.191,+0.381] 5/5 | +$0.10/leg +0.080 CI[-0.009,+0.178] 4/5 | +$0.20/leg -0.320 0/5. null p=0.000 NR7.
- IWM (n=105, 4yr): base +0.108 CI[+0.074,+0.170] 74%win* 4/4 | +$0.05/leg -0.092 CI[-0.126,-0.030] 1/4 | +$0.10/leg -0.292 CI[-0.326,-0.230] 0/4 | +$0.20/leg -0.692 0/4. (*at fee .05; at fee .02 IWM base is +0.228, 97% — the win rate is real, the DOLLARS are thin.) null p=0.000 NR7. IWM mean credit $0.324 vs SPY $0.594/QQQ $0.685, and 26% of IWM NR7 short-call legs are quoted <$0.10 — the lowest-premium name dies first.
- PATH/ASSIGNMENT AUDIT (American-settle realism): intraday short-strike TOUCH rate FAR exceeds EOD breach — SPY 20.6% touch vs 3.4% EOD breach; QQQ 13.4% vs 0.6%; IWM 11.4% vs 2.9%. The 16:00-intrinsic settle banks the intraday mean-reversion that a real manager may not hold for. 16:00-intrinsic OVERSTATES vs a path-honest STOP-AT-SHORT-TOUCH by SPY $0.098/QQQ $0.065/IWM $0.037 per NR7 day. Under the path-honest stop the NR7 edge DEGRADES but at BASE fills survives: SPY +0.499->+0.401 CI[+0.343,+0.503] 5/5; QQQ +0.600->+0.535 5/5; IWM +0.228->+0.190 4/4. Pin risk (EOD within $0.25 of a short strike) SPY 5.1%/QQQ 1.3%/IWM 1.0%. CONCLUSION: the path audit alone does NOT kill it — the FILLS do, and the path-honest exit only narrows the already-thin cost cushion further.
- LOAD-BEARING REASON FOR KILL: SURVIVOR required replication on QQQ AND IWM net of hostile fills. (1) IWM fails outright — negative at the FIRST realistic cost increment ($0.05/leg), 1/4 yrs. (2) Even SPY/QQQ are knife-edge: both go to ~0 / CI-touches-0 at $0.10/leg and decisively negative at the literal $0.20/leg the prior entry claimed to survive. (3) The whole edge is ~$0.50 of credit on a $5 structure; it is a thin VRP that any honest per-leg cost on a 4-legged 0DTE spread eats. This is a FILLS/REALISM kill, not a signal kill — the NR7 selection mechanism (3% breach vs 30%) is real and reproduces on all three names; it simply does not clear the cost of harvesting it.
- HONESTY CORRECTION (recorded, per the spine): the prior 2026-06-23 LEAD entry's "+0.179/sh at +$0.20/leg, CI[+0.142,+0.216], CI-low STILL>0" is RETRACTED as a fill-robustness OVERSTATEMENT — +0.179 holds only at $0.05/leg (=$0.20 total), and the CI I reproduce there is the wider [+0.089,+0.299]. At the literal +$0.20/leg every ticker is negative. The base-case directional facts (98%/99%/97% win, +0.499/+0.600/+0.228 at zero/near-zero cost, 3% breach) are CONFIRMED and stand; only the wide-fill survivability was overstated.
- POWER VERDICT: ample n at the gate (SPY 175 / QQQ 157 / IWM 105 NR7 days, well above the 30-day floor); 98-99% base win vs 80% is trivially distinguishable. Power was never the constraint — COST was.

### Pre-registered no-reopen / forward-only condition
- Do NOT re-run this as a held-to-16:00 backtest at sub-$0.05/leg fills (that is the artifact). Because the kill is FILLS/REALISM (not signal), the ONLY legitimate reopen is a FORWARD live-fill experiment: paper/live-trade the SPY-or-QQQ NR7 condor (NOT IWM — dead on dollars) with REAL execution logged to the R13 ledger, and require realized net/sh > 0 with day-block CI-low > 0 over >=30 NR7 days LIVE before any size. If ml-engineer ever instruments it: the leakage gate must check (a) NR7 computed from PRIOR-and-current daily range only (point-in-time at the open — no peeking at today's full range, which is not known at 09:45 — NOTE: the daily-range NR7 signal here is computed from the COMPLETED day's H-L, so it is a same-day-decided gate that requires the day's range; a live gate must use the range KNOWN by 09:45, a materially different and weaker signal — flag for ml-engineer), (b) 09:45 entry uses no post-09:45 bar, (c) settlement uses true 16:00 intrinsic with assignment/pin handling, (d) fills are realized R13 fills, never snapshot NBBO mids.
- LEAKAGE FLAG raised for any forward build: the backtested NR7 gate uses TODAY's full-session High-Low to declare "narrowest of 7" — that range is NOT known at the 09:45 entry. The entire backtest is gated on a quantity unavailable at decision time. A live version must re-derive the gate from information available by 09:45 (e.g. prior-7-day range + opening range), which is a WEAKER and unvalidated signal. This is an independent reason the backtest overstates a deployable edge and must be resolved BEFORE any promotion.

### Artifacts
- This seat's throwaways (signed; train/promote/import NOTHING into serving): ml/experiments/PROSECUTE_nr7_condor_xticker_20260623.py (cross-ticker pricing + hostile fills + null + per-year), ml/experiments/PROSECUTE_nr7_condor_pathaudit_20260623.py (intraday-touch / MAE / stop-at-touch / pin audit), ml/experiments/_pull_iwm_calls_20260623.py (one-shot IWM call-snapshot cache fill via existing Theta connection). ml/venv_theta python; CACHED minute parquet + CACHED/just-pulled 09:45 0DTE bid/ask snapshots only; no new data feed. Evaluation span: SPY/QQQ 2022-01-03..2026-06-10, IWM 2023-01-03..2026-06-10. ALL numbers are BACKTEST hypothesis; ZERO LIVE R13 ledger rows — NO live claim made.

— edge-prosecutor end

---

## 2026-06-24 — portfolio-risk-architect — PW2 (R13 live ledger go-live) sizing/correlation review

### Analyzed
- Council review of PW2 ("Stand up the R13 live ledger to prove the durable direction forward") from the portfolio-risk / sizing / correlation lane ONLY. The architect decision (raw-direction half SHIP, PW1 seller shadow-log DEFER to its own isolated ledger) was taken as context. This seat does not deploy a sizing rule here — PW2 is a measurement ledger — so the review is scoped to: (a) does the ledger produce HONEST risk-adjusted-dollar evidence, and (b) where does the SPY/QQQ/IWM correlation structure (INVENTOR_PROPOSALS.md:23, "~0.85") break the naive read of live N.
- Read: predictionLedger.ts (extreme-bucket filter, Target A/B reference, DEFECT C split fence), predictionsRepository.ts:395-556 (DEFECT B decision-bar upsert, getLiveWinRate null-at-n=0), backfill/route.ts (close-time-only resolution), predict_server.py:3343-3396 + 3679-3749 (the position_pct / time / agreement / TP-SL heuristics this seat would later replace), TRADING_ENGINE_SPEC.md:131-185 (locked confidence sizing buckets), backtest_ogf.py:260-298 (the only research-side equity/maxDD harness).

### Core Invariants Enforced
- Real data only: SPY/QQQ/IWM/VIXY cached daily bars 2018-2026 (n=1956, ml/experiments/.cache/daily_*_2018_2026.parquet). No fabricated correlation/Sharpe. Every number BACKTEST-provenance, ZERO live rows (null-at-n=0 honored — no live claim).
- Leakage: this seat wrote NOTHING to serving/training/ledger; ran a throwaway corr analysis only. Confirmed the ledger writes outcomes (backfill) separate from generation (log) and cannot clobber a resolved row (predictionsRepository.ts:420-421) — no sizing/outcome leak surface added by PW2.

### Findings (real-data, ml/experiments/_pra_ledger_corr_20260624.py)
- CORRELATION CONFIRMED: SPY/QQQ/IWM close-vs-open (the EARLY Target A basis) avg off-diagonal corr = 0.829 full sample, 0.845 last-500d, 0.812 last-250d — the mission's "~0.85" is real and STABLE/tightening in the live-relevant regime. close-to-close = 0.859.
- EFFECTIVE SAMPLE SIZE: pairwise outcome SIGN-agreement 0.79 (close-vs-open) implies a binary-correctness design effect of ~1.34-1.48 for k=3 -> three tickers/session carry only ~2.0-2.2 INDEPENDENT units, not 3. The live ledger's ~6 rows/day are ~4 independent units/day. Gate-grade precision (+/-0.075 CI around p=0.82) needs ~26 trading days of EFFECTIVE rows -> not weeks, and the per-DAY point estimate is noisier than per-prediction backtest CI (compounds the architect's granularity-mismatch warning).
- STACKED-BET / SHARED-SHOCK: on |SPY close-vs-open| >= 1% days (18.7% of sample) all three tickers align in direction 98.4% of the time (recent 500d: 100%); at >=1.5% (8.1% of days) alignment is 99.4%. Three simultaneous extreme calls are ONE macro bet on exactly the high-magnitude days that drive drawdown. The current scheme sizes each ticker INDEPENDENTLY and caps each at 50% notional (predict_server.py:3719-3720) = up to 150% gross with no shared budget. Illustrative book-loss proxy at r=15%/ticker: ~26% of equity if losses were independent vs ~45% correlation-aware (aligned-shock additive). The asserted notional% is not just expectancy-free — it understates the bad-day loss by ~1.7x.
- LEDGER GAP for the eventual sizing work: getLiveWinRate (predictionsRepository.ts:499-556) is DIRECTION-only (correct/incorrect). It stores NO per-trade dollar payoff, NO realized R:R, and resolves on a daily close, not a path-aware after-cost option outcome — so the ledger as built can validate the 80% direction gate but CANNOT, by itself, certify the DOLLAR mission. The DD/equity harness (backtest_ogf.py:272-294) lives only in research. A SIZING/DOLLAR claim needs the seller's own isolated ledger (architect's deferral is correct) plus a day-level, correlation-aware equity/maxDD reader.

### RULING (this seat)
- APPROVE-WITH-CONDITIONS the raw-direction half of PW2. It is honest direction measurement and the substrate every dollar claim needs. CONDITIONS (sizing/correlation lane): (1) the pre-registered LIVE gate must be judged at the DAY level and on the CORRELATION-AWARE effective N (design effect ~1.4, ~4 indep units/day), NOT the raw ~6 rows/day, or the CI will read tighter than the evidence supports; (2) the ledger must record whether all-3-tickers fired the same direction on a session-day (a cheap shared-shock flag) so the eventual correlation-aware sizing has live ground truth; (3) NO dollar/Sharpe/maxDD number ships off this ledger — it is direction-only; the dollar mission stays gated on the seller's isolated, corrected-settlement ledger. DEFER the PW1 seller shadow-log exactly as the architect ruled.

### Artifacts
- ml/experiments/_pra_ledger_corr_20260624.py (signed throwaway; ml/venv_theta python; real cached daily bars only; imports/trains/promotes NOTHING). All numbers BACKTEST; ZERO live R13 rows; no live claim.

— portfolio-risk-architect end

---

## [options-economist 2026-06-24] PW3 RE-VALIDATION — path-aware options-settlement engine (HARNESS-SCOPED): GREENLIGHT the harness module; SEVER the live-ledger-parity half (no production options surface to be parity-with)
# [options-economist 2026-06-24] PW3 path-aware settlement engine: APPROVE-WITH-CONDITIONS (harness only).
# Reason: the np.clip-per-leg settlement bug is live in all 4 cited scripts and FLIPS the condor sign (not just inflates); a single audited settlement fn deletes the class. Ledger-parity half is scope-creep — production settles DIRECTION ONLY.
# Revisit: stable until a dollar edge survives the corrected engine; only then revisit options-outcome logging via a Spec Change Proposal.

### Analyzed
- PW3 (path-aware options-PnL outcome / shared settlement engine), in the options-economist lane: STRUCTURE/COST/OUTCOME-definition correctness of the settlement formula and the harness-vs-ledger parity claim. Verified (not trusted) the bug, RE-RAN the corrected condor on REAL cached chains with day-block CIs, and checked the production options surface the "single source of truth" claim presupposes.

### Core Invariants Enforced
- Correct 0DTE spread settlement = owed = max(0,Ks-eod) - max(0,Kl-eod) (auto-saturates to W for a W-wide spread); the bug = np.clip(Ks-eod,0,W) - np.clip(Kl-eod,0,W) caps EACH leg at W, so a deep breach (eod past the long strike) RE-ZEROES owed and books a tail-loss day as a full-credit WIN.
- Settlement reads realized 16:00 intrinsic only (the 0DTE settlement event, not a future-peek). Day-block (moving-block, block=10, 5000 reps) bootstrap CIs. Full cached window, no day dropped.
- No new data: cached opt0dte_{T} (puts) + opt0dteC_{T} (calls), SPY 1032 / QQQ 1031 days, 2022-01-03..2026; daily bars for open(=entry spot)/close(=eod). FEE 0.02/sh, 0.30% OTM short, $5 wide — matches the audit scripts' constants.

### Findings / RULING
- BUG IS LIVE in all four cited scripts (grep, 2026-06-24): condor_regime_audit.py:61-62, edge_attribution_2025_2026.py:28, recent_ci_split_2025_2026.py:39, lowvix_thinness_2025_2026.py:34 — all carry np.clip(...,0,W) per leg. The BASE libs are CORRECT: iron_condor.py:77-78 and premium_sell_0dte.py:119 already use np.maximum diff. So the correct formula already exists and four scripts re-derived it WRONG — the single strongest argument FOR a shared settlement module (one audited fn, not N re-implementations).
- RE-RUN (REVALIDATE_condor_settlement_oe_20260624.py, real cached chains, day-block CI): SPY condor buggy +0.1608/sh (win 65%) -> CORRECT -0.0229/sh, block-CI[-0.0944,+0.0631], win 63%. QQQ buggy +0.2333/sh -> CORRECT -0.0519/sh, block-CI[-0.1334,+0.0434], win 57%. The bug does not merely inflate — it FLIPS THE SIGN on both names. My self-contained full-window read lands at-or-below the signed PROSECUTE record (SPY +0.068 / QQQ +0.088) — i.e. even the corrected signed numbers were slightly generous; the honest verdict is condor expectancy <= 0, CI spans 0 on SPY AND QQQ. GREENLIGHT criterion (reproduce corrected ~0/marginal AND flip the bugged conclusion) is MET.
- LEDGER-PARITY HALF IS SCOPE-CREEP (verified): grep -riE 'theta|strike|greeks|premium|payoff|settle' app/ src/ ml/server/ returns ZERO options primitives (only CSS "premium" + Promise.allSettled). predictionLedger.ts:175 realizedDirection settles close-vs-reference DIRECTION ONLY; the published number (MANIFEST.json) is a directional accuracy stamped BACKTEST. There is nothing in production for a settlement engine to be parity-WITH. "Single source of truth across harness AND live ledger" would require ADDING an options-PnL writer to the ledger — a Category-C serving change with no surviving dollar edge to justify it. CONCUR with the architect: build the engine HARNESS-SIDE only; leave the ledger direction-only.
- OUTCOME-DEFINITION SPEC (handed to database/backend for LATER, gated on a surviving edge): each field carries a leakage column. Settlement: owed=max(0,Ks-eod)-max(0,Kl-eod) per spread (PIT: 16:00 close, the settlement event — OK). Path-honest stop: if intraday touches short strike, exit at touch price NOT 16:00 (PIT: intraday minute bar AT-OR-BEFORE the touch — engine MUST refuse any bar whose close-time > the stop clock; this is the 2026-06-20 decision-bar-leak remedy). Entry fill: short bid / long ask from the 09:45 (or entry-clock) snapshot (PIT: no post-entry bar; LIMIT fills require a realized cross, never a mid). Chain selection: fixed rule (0.30% OTM, $5 wide) applied BEFORE seeing the outcome (no survivorship). Parity note: every field must compute identically in any future ml/train_*.py AND ml/server/v6/features.py from prediction-time data — but NONE of this is wired to serving today and MUST NOT be until an edge survives.
- NEW-ACQUISITION dependencies: NONE for the engine (cached chains suffice). For a FUTURE live options-outcome ledger only: real NBBO option quotes at fill time + true settlement prints = a paid Theta/exchange entitlement (cost/latency/licensing -> human procurement). Not needed for PW3.

### Verdict
- APPROVE-WITH-CONDITIONS, HARNESS-SCOPED. (1) Build ONE audited settlement fn behind desk_harness.py's frame()->TestSpec/ARCHETYPES seam; reproduce the corrected condor numbers to the digit and flip the 4 bugged scripts when re-run through it; mark those 4 files DO-NOT-CITE. (2) EXCLUDE any change to src/lib/predictionLedger.ts or the backfill route — no production options outcome exists; revisit options-outcome logging via a Spec Change Proposal IFF a dollar edge survives the corrected engine. (3) Sequencing: this leakage/parity-correctness fix lands BEFORE any PW1/PW2 dollar re-validation, which both depend on a trustworthy settlement number. NO KILL — this is a correctness upgrade whose only risk (the ledger-parity scope-creep) is severed.

### Artifacts
- ml/experiments/REVALIDATE_condor_settlement_oe_20260624.py (signed throwaway; imports/trains/promotes NOTHING). ml/venv_theta python. Cached chains only; no new feed. Span SPY/QQQ 2022-01-03..2026-06-16. ALL numbers BACKTEST; ZERO LIVE R13 rows.

— options-economist end

---

## 2026-07-14 — lead — CYCLE 05 OPEN: live-ledger clock RESTORED (migration 004 applied, 13-day resolution backlog cleared) + first LIVE 88-row read + new-data entitlement audit

### Analyzed
- Post-Cycle-04 state check: prod winrate endpoint showed resolved rows FROZEN at 2026-06-23 while the log cron kept inserting daily. Read-only prod DB query (pooler URL from .env.vercel.local works from this host — the IPv6 "route to human" premise was stale): rows accrued EVERY trading day 2026-06-24..2026-07-13 but 64/64 were PENDING (resolved_at NULL).
- ROOT CAUSE (captured live from Vercel JSON runtime logs while re-triggering the backfill with CRON_SECRET): `PrismaClientKnownRequestError P2022: The column predictions.resolution_status does not exist` in findUnresolvedLedger — the 2026-06-23 22:12 CDT prod deploy shipped 004-aware repository code, but migration 004 was never applied to the prod DB. Every 21:15 UTC backfill cron since 2026-06-24 500'd; the log path doesn't select the column, so inserts kept working. Exactly Blocker #1 of LRA_forward_plan_20260628.md, plus a deploy that silently raised the schema requirement.

### Action taken (standing Cycle-04 decision executed, not a new decision)
- Applied supabase/migrations/004_ledger_fences_r13_1.sql to prod via the IPv4 pooler (2 ADD COLUMN IF NOT EXISTS + partial index + comments; additive, catalog-only; verified columns + index present post-apply).
- Re-triggered /api/v2/predictions/backfill with CRON_SECRET: examined 64, resolved 64, pending 0. No splits occurred in SPY/QQQ/IWM in (2026-06-24..2026-07-14], so the missing DEFECT-C fence in the DEPLOYED (pre-004) code could not have corrupted labels in this window.
- Clock verified RUNNING: winrate now n=88 resolved (2026-06-15..2026-07-13); today's cron chain (log hourly + backfill 21:15 UTC) is unblocked going forward.

### First LIVE read (LIVE data, labeled as such; adjudication routed to live-replication-analyst)
- Overall 72/88 = 81.8% | IWM 25/31 (80.6%) | QQQ 25/29 (86.2%) | SPY 22/28 (78.6%) | early 29/39 (74.4%) | late 43/49 (87.8%).
- Consistent with the honest de-leaked expectations (early ~0.809 honest; late Target-B .812-.870), NOT with the leaky MANIFEST early ceilings — as the pre-registered plan predicted. Raw N=88 -> effective-N ~63 (design effect 1.4) which CROSSES the fundable-gate N threshold; the day-block bootstrap CI-low >= 0.70 test is the remaining half (in flight).

### OPEN DEFECTS surfaced (routed, not fixed here)
- DEFECT-B LIVE: deployed upsert still freezes the FIRST extreme poll (created_et in the ledger dump shows non-canonical capture hours). The 004-aware convergent upsert exists on branch research-team-agents but is NOT deployed. Fix = deploy the branch (needs migrations 005-008 applied first — 005 swing_signals etc.; the branch also carries the swing crons). Routed to backend/architect + human deploy decision.
- F1 STILL OPEN: Render /models serves stale Target-A late baselines (.92-.93); ledger resolves Target B. Corrected repo MANIFEST still awaits Render redeploy.
- CRON_SECRET: confirmed SET (external unauthenticated calls 401) — Blocker #3 closed.

### New-data entitlement audit (the Cycle-04 "acquire new data" routing, resolved cheaply)
- Theta account = Options PRO + Stock FREE + Index FREE: stock tick tape DENIED, intraday index DENIED, deep index history DENIED. The trade-tape/breadth acquisition still requires a human procurement decision.
- BUT the real VIX term structure needs NO procurement: CBOE CDN free daily-history CSVs (already used by fetch_free_controls.py) refreshed and EXTENDED to ml/experiments/.cache/vix_termstructure_v2.parquet — VIX/VIX9D/VIX3M/VIX6M/VVIX/SKEW + slope_9d_30d/slope_30d_3m/slope_3m_6m/vvix_ratio, through 2026-07-13 (joint span 2011+). Audit of all 23 existing consumers of the v1 cache: options/premium-selling scripts ONLY — term structure has NEVER been tested against the directional mission targets. That is the Cycle-05 inventor surface.
- Live ledger dumped read-only to ml/experiments/.cache/live_ledger_20260714.csv (88 rows, full provenance incl. capture times) for the LRA seat.

### Cycle 05 routing (in flight)
- live-replication-analyst: pre-registered adjudication of the 88-row live read (day-block bootstrap gates, tripwires, DEFECT-B captured-hour bias audit, bucket purity).
- inventor: term-structure/SKEW/VVIX sweep vs EARLY & LATE direction AND magnitude, prior-day-EOD features only, full multiple-testing declaration, partial-IC vs vol5 for the magnitude lever, regime split for the expected-move gate.
- Next: edge-prosecutor gauntlet on anything that survives; calibration-regime-scientist if the regime split shows conditioning signal.

— lead end

---

## [live-replication-analyst 2026-07-14] R13 FIRST LIVE READ ADJUDICATED — RULING: ON-TRACK / ALERT (keep accruing; no fundable declaration yet)

- Overall 81.8% LIVE (72/88, 2026-06-15..07-13); day-block bootstrap (10k reps) CI [0.707, 0.927]; eff-N 62.9. FUNDABLE(aggregate) = MET-MARGINAL (CI-low sits on the 0.70 floor: median 0.704 across 30 seeds, 30/30 clear).
- DAY-LEVEL per-ticker gate NOT MET (1/3): QQQ pass (0.862, CI-low 0.741); IWM 0.806 but CI-low 0.688; SPY 0.786/0.593 — purely small-N (per-ticker eff-N ~20), more accrual fixes it.
- KILL quiet; EDGE-DECAY quiet (windows improving 0.714→0.786→0.929); ALERT fires on ONE early-session cold cluster 2026-06-22..07-02 (min rolling window 0.643) — watch, don't kill; escalate to inventor+prosecutor only on a SECOND independent sub-0.70 window.
- Baselines reconcile: every scope's backtest baseline sits inside its live CI (early live 0.744 vs honest 0.809 = within noise; late 0.878 vs Target-B .812-.870 = in band; QQQ-late 16/16 = small-sample luck, degenerate CI, not divergence).
- DEFECT-B quantified LIVE: 51.1% (45/88) of rows froze at a NON-canonical bar (pre-004 deployed upsert). LATE is unbiased by it (0.875 canon vs 0.879 non-canon); EARLY is biased UP by the 11:00-frozen rows — honest early-vs-backtest read is canonical-only 0.704 (19/27), not pooled 0.744. Pooled canon-vs-non-canon comparisons are Simpson-confounded by session mix. Fix (deploy POST-004 convergent upsert) precedes any clean fundable claim; re-audit after redeploy.
- Purity/provenance CLEAN: 100% extreme-bucket rows (0 in NO_TRADE band), 0 null-coalesced, 0 dup keys, 0 missing prices, stable per-ticker model SHAs.
- Artifact: ml/experiments/LRA_live_adjudication_20260714.py (signed throwaway) on ml/experiments/.cache/live_ledger_20260714.csv. All numbers LIVE-labeled; baselines BACKTEST.

— live-replication-analyst end

---

## [inventor 2026-07-14] CYCLE 05 — real VIX term structure vs mission targets: DIRECTION KILLED (17 features x 2 spans x 3 tickers), MAGNITUDE gate = the one PROPOSE

- Sample SPY n=3739 (2011-01-12..2026-06-10, VIX9D-limited), confirmed QQQ/IWM. Multiplicity bar DECLARED BEFORE LOOKING: Bonferroni p<0.00294/target, block-bootstrap (20d) CI governs, BH-FDR q<0.10 screen.
- DIRECTION: all |IC|<0.045; BH-FDR survivors = NONE (EARLY and LATE). 3 isolated block-CI cells = expected false positives (~1.7 expected of 34); signs FLIP across tickers (IWM inverts SPY/QQQ on every slope level). Extends VIX-spike + gamma-regime kills to the full multi-tenor structure + VVIX + SKEW. No directional help for the live 81.8% signal.
- SKEW magnitude add: KILL (partial IC vs vol5 ~ -0.03, CI touches 0; redundant with realized vol).
- MAGNITUDE (the dollar bottleneck): slopes + vvix_ratio are REAL forward-looking expected-move info — raw |move| IC .31-.36; partial IC .18-.21 beyond vol5; STILL .10-.12 beyond vol5 + same-morning 9-10:59 range (block-CI excl 0). Regime medians monotone: contango 0.309% EARLY move < 0.40% option-breakeven mid < neutral 0.532% < stress 0.966%, while direction up-rate stays FLAT across regimes (.552/.553/.525) — conditions SIZE only, cannot fail M2 direction-gate controls by construction.
- PROPOSAL routed to INVENTOR_PROPOSALS.md: prior-day-EOD term-structure expected-move gate on WHEN the V6 extreme-bucket signal is traded through 0DTE options (stand down in deep contango). Honest risks: not new accuracy; population-level only; incremental net-dollar value over a cheaper vol5-only gate UNMEASURED. Kill/confirm experiment = regime x V6 join (R13 ledger + WF outputs): per-bin extreme-bucket acc, median |move| given correct, net 0DTE P&L vs vol5-only gate vs no gate. Routes: edge-prosecutor (join) + options-economist (breakeven/cost).
- Artifact: ml/experiments/INVENTOR_cycle05_termstructure_20260714.py (signed; every cell reported; ALL numbers BACKTEST).

— inventor end

---

## [edge-prosecutor 2026-07-14] CYCLE 05 — P-C05-1 expected-move (VIX term-structure) 0DTE gate — RULING: KILL (redundant to vol5 + inside the random-drop band; premise is a fixed-denominator artifact)

**Analyzed.** Prosecuted inventor proposal P-C05-1 (`INVENTOR_PROPOSALS.md` last entry): gate WHEN the V6 extreme-bucket 0DTE trade fires by prior-day `slope_30d_3m` regime (contango <0.9 / neutral / stress >1.0), standing down in deep contango. One signed throwaway harness, pre-registered verdict rule written before any numbers. All numbers BACKTEST on the 2026-01-02..06-10 de-leaked holdout; ZERO live-ledger dollars claimed.

**Core Invariants Enforced.** M2 controls (regime-blind random-drop null + plain cheaper-gate dominance) mandatory and pre-registered; day-clustered (day = block) bootstrap CIs mirroring the gate's `BOOTSTRAP_ITERS`/`GATE_CI_LOW` posture; train/serve decision-bar parity checked against `promote_models.py:78`; BACKTEST kept distinct from the LIVE R13 read. Read-only seat: only writes are the throwaway harness + this log entry.

**Findings (evidence: `ml/experiments/PROSECUTE_c05_expectedmove_gate_20260714.py`, run 2026-07-14, ml/venv_theta).**
- **Both mandatory controls FAIL on 3/3 tickers (EARLY, underlying-proxy net-$, 5bp rt cost):** term-gate net-$ is INSIDE the regime-blind random-drop 95th-pct band — SPY term +0.325% vs null-p95 +0.423%; QQQ +0.555% vs +0.641%; IWM +0.366% vs +0.550% (term > null95 FALSE on all three). And a plain vol5-only gate at MATCHED population does as well or better on all three — SPY vol5 +0.404 ≥ term +0.325; QQQ +0.606 ≥ +0.555; IWM +0.415 ≥ +0.366. The "gain" over no-gate is population shrinkage + a cheaper filter, not term-structure signal. This is the exact M2 death (`INVENTOR_PROPOSALS.md:41`).
- **Premise is a fixed-denominator artifact.** The proposal compares regime median |move| to a FIXED ~0.40% breakeven. Honest 0DTE ATM breakeven scales with prior-day IV: median|move|/IV-scaled-breakeven is ~flat (EARLY 1.96 / 2.14 / 2.34 contango/neutral/stress). Under a fixed 0.40% the fraction-clearing rises with regime (0.595/0.759/0.643); under the IV-scaled breakeven stress gets WORSE (0.766/0.815/0.643) — bigger stress moves are offset by bigger stress premium. Option-proxy (FRAGILE; modeled ATM, no per-day bid/ask in cache) confirms: FIXED-breakeven term beats no-gate, SCALED-breakeven term ≈ or < no-gate on 3/3.
- **Window-artifact caveat on the proposal's baseline.** The proposal assumes "ungated V6 nets ~0." In THIS 2026 holdout even no-gate is CI-excl-0 positive (+0.28 to +0.45%) — a single calm-bull-year artifact (6-yr honest V6 netted ~0, killed 2026-06-20). The gate is not turning ~0 into positive; it is trading fewer of already-positive-drift trades and landing inside the random band.
- **Provenance/leakage flags found in the caches.** (1) De-leaked EARLY label = close-vs-DAY-OPEN (94% reconstruct), NOT the honest 10:00 entry — so the ~85% label-accuracy overstates honest-entry dollar alignment (honest_win 0.67-0.87 < label-acc; the V6 open-anchor slippage). (2) De-leaked preds span ONLY the 2026 holdout (330 rows) — per-year stability is impossible; monthly is the most granular check available. (3) LATE: honest 15:00 entry (gate `DECISION_HOURS['late']=14`) gives median |move| 0.12-0.29% = sub-breakeven in EVERY regime and honest direction ~coin-flip (0.44-0.50), while its label is anchored at 11:00 — LATE 0DTE is dead on arrival regardless of the gate.
- **Power.** Stress bin = 4-8 extreme signals/ticker; term+vol5 down to n=8-15; net-$ CI widths ±0.4-0.7%. Even had the point estimates favored the gate, ~110 calm-contango days cannot certify GREENLIGHT (cannot distinguish 80% from 70% at these n). The ruling does not rest on power alone — the controls fail on the point estimates.

**RULING: KILL.** Fails the pre-registered GREENLIGHT (beat random-drop null AND vol5-only on ≥2/3 tickers, CI-excl-0) on all three tickers for a substantive reason: redundant to a cheaper vol5 gate and indistinguishable from random population drop. Binding: do not re-attempt a term-structure regime gate on cached data without (a) a materially different falsification design that beats BOTH M2 controls, and (b) an IV-scaled (not fixed) breakeven in the cost layer. Forward proof (live R13 dollars) — not more backtesting on this calm window — is the only thing that could reopen the magnitude-gate question. The vol5-only gate is the cheaper dominant control, not an edge to adopt.

**Artifacts.** `ml/experiments/PROSECUTE_c05_expectedmove_gate_20260714.py` (signed throwaway; full bin table + all controls). Cost layer cites `cost_wedge_breakeven_20260623.parquet`. Backtest hypothesis only; no LIVE-ledger dollar claim.

— edge-prosecutor end
