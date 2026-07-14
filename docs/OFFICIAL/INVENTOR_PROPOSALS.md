# Inventor Proposals — Features & Model Plans

## Cycle 04 — 2026-06-28: the last two leads KILLED — forward proof is the only path

Six-seat parallel desk run on the post-06-24 frontier (NOT the dead families). Full record + per-seat signatures: `ARCHITECT_LOG.md` 2026-06-28. All numbers BACKTEST on cached data, ZERO live R13 rows.

- **PW1 (V6-direction-gated QQQ 0DTE put-seller) — was POST-AUDIT BLOCK → now KILLED.** The +0.246/sh reproduces but is a ~14-min execution peek (decision-bar leak): adverse-execution subset +0.005/sh CI[−0.308,+0.189], leak inflates monotonically with the peek window, served-vs-honest prob direction-flips ~20-25% of gated days, and a parity-clean ≥10:00 price is uncomputable on the cached 09:45 chains. Same death as the V6 SURVIVOR. **Do not re-cite the +0.246; do not re-run on these chains — resolve forward.**
- **Cash-settled XSP/SPXW VRP (the one untested constructive lead) — KILLED.** XSP 0DTE put-spread −0.042/sh CI[−0.136,+0.069], negative every year present; cash-settlement saves only ≤0.017/sh (assignment removal) vs a structural −0.042 thin-credit/wide-spread deficit; 2022 negative on every proxy. (`spxw_entry_*` are 45-DTE PUTS-ONLY = the dead PW4, not 0DTE.) **Do not re-pitch cash-settlement as the VRP fix.**
- **Regime-conditioning the pure 0DTE put-seller — CERTIFIED NULL.** Ungated seller CI-low<0 before gating; 0/22 PIT regime subsets clear CI-low>0; calm-day win-rate lift fails BOTH M2 controls (population-shrinkage, not regime edge). The seller lane is closed.
- **Backlog (inventor):** no untested directional signal survives an IC pre-check on cached data (all |IC|≤0.05); magnitude is predictable but non-directional and below breakeven. Ranked NEW-DATA acquisition for human procurement: #1 trade-level equity tape/NBBO (signed-flow/sweeps, ~$200/mo — the only untested intraday directional mechanism), #2 intraday breadth (Polygon grouped-daily, near-free, IC-testable now), #3 real I:VIX term structure (marginal). DO-NOT-BUY GEX/option-flow (already in hand, feed killed families).

**Cycle 04 conclusion:** cached OHLCV+VIXY surface exhausted for direction AND the VRP seller. Forward program = apply migration 004 to prod (start the live ledger on the honest ~80% raw direction) + redeploy the corrected Target-B MANIFEST + route the tape/breadth acquisition to a human. More backtesting on cached chains is spent.

---

## Run 2 — 2026-06-24: profit-translation pathways (real ThetaData + corrected settlement, before/after leak audit)

Full research-desk loop (architect-led; council before/after ML-pipeline leak audit; operator steers: re-validate the prior "winners" on REAL option data + corrected settlement, be optimistic but honest, every change must raise system integrity). 5 ranked pathways; all numbers BACKTEST on cached real ThetaData/Polygon, ZERO live R13 rows. Full record + per-seat signatures: `ARCHITECT_LOG.md` 2026-06-24. Workflow run `wf_28cb426d-75b`.

> ### Standing context after this run
> The PRE-audit re-classified the floating "winners": the **NR7 0DTE condor "strongest lead" = SURVIVORSHIP** (NR7 selects forward-low-vol days; CI excludes zero but the fat tail is un-sampled) → WATCHLIST not survivor; the **put-spread/condor "survivors" = settlement-bug** (np.clip per-leg, ~3.6× inflation; corrected SPY~0/QQQ marginal/IWM neg, XSP neg every year) → NO TRADE; the **np.clip bug is STILL LIVE** in 4 scripts (condor_regime_audit.py:61, edge_attribution_2025_2026.py:28, lowvix_thinness_2025_2026.py:34, recent_ci_split_2025_2026.py:39 → DO-NOT-CITE). The **gate decision-bar at `promote_models.py:354` (`h <= dec_hour`) is UNFIXED** — MANIFEST EARLY 0.86-0.90 / LATE 0.81-0.87 are leaky ceilings; honest EARLY direction ~80.9% (bucket population ~halves).

| # | Pathway | Kind | Decision | Crux |
|---|---|---|---|---|
| PW1 | V6-direction-gated 0DTE put-spread seller | forward-edge | **APPROVED-WITH-CONDITIONS → POST-AUDIT BLOCK** | Lone dollar lead: QQQ gate≥0.65 **+0.246/sh, FWER p=0.0010, positive every year incl. 2022**; SPY FWER fails (p=0.0645), IWM dropped (tail-KILL). BLOCKED: served prob_a reads the ~10:59 hourly close but the chain is priced at 09:45 = the decision-bar leak that killed the V6 SURVIVOR; served-vs-WF prob disagree ~27% of days. Pin one decision-bar convention end-to-end + re-clear CI-low>0 on the served series before any greenlight. Proof = forward ledger, not backtest. |
| PW2 | Stand up the R13 live ledger (prove direction forward) | go-live | **APPROVED-WITH-CONDITIONS** (best-for-production) | Only path to a fundable LIVE claim (0 live rows today). Apply migration 004 to prod Supabase (IPv4 path — still not applied) + confirm CRON_SECRET; pre-register an ABSOLUTE day-level gate (extreme-acc≥0.80, day-block CI-low≥0.70 on ≥2/3 tickers) on correlation-aware effective N (~2 indep units/day); publish null until N accrues (~8-10 months/unit). Direction-only ledger may never ship a dollar number. |
| PW3 | Path-aware options-PnL settlement engine | methodology | **APPROVED-WITH-CONDITIONS** (harness-scoped) | One audited `owed=min(max(Ks-eod,0)-max(Kl-eod,0),W)` + reject-fill-from-bar-closing-after-entry + day-block CI, behind the desk_harness seam → structurally deletes the np.clip bug class. GREENLIGHT = reproduces signed corrected numbers + flips the 4 bugged scripts + asserts fire on synthetic breach/close-after-entry. STOP-THE-LINE on any production touch (ledger stays direction-only). |
| PW4 | 45-DTE put-spread forward-resolve | re-validation | **KILLED** | "+13%/yr, 90%-win" was a sparse-strike WIDTH artifact (realized width median ~$270 not $75; edge monotone-in-width, NEGATIVE at $25-50; n→13 at discipline) with -91.4% overlapping-hold max-DD (Calmar 0.04, dominated by T-bills). Honest block-CI WIDER not closer; both KILL gates fired. |
| PW5 | Recalibrate cutoff to enlarge the ≥0.75 bucket | methodology | **KILLED / CERTIFIED NULL** | Purged-WF isotonic/Platt/temperature do NOT enlarge the bucket at constant 80% (0/6 ticker-heads greenlight). V6 RF already roughly calibrated at extremes; only lever is a higher cutoff (fewer shots). Downstream of the KILLED directional dollar edge anyway. Re-open only if the probability SOURCE changes. |

**Net:** no new shippable edge (correctly). The forward program = **PW2** (start the only honest proof clock on the durable direction) + **PW3** (delete the settlement-bug class) + reconcile the **PW1** decision-bar before its QQQ dollar lead can be trusted; new alpha needs genuinely new data (real I:VIX/GEX/order-flow) routed to a human, or the cash-settled XSP VRP re-test.

---

**Run 1: 2026-06-13.** Research output from the `inventor` council seat. Aimed at the mission: >80% extreme-bucket accuracy (prob ≥0.75/≤0.25), measured honestly out-of-sample. Every item is leakage-pre-checked and parity-flagged. **Proposals only — nothing here trains or ships. Every adopted item routes through `ml-engineer`'s leakage gate + purged walk-forward before promotion.**

> ### ⛔ RESULT — Top bet (M1-core 4 features): TESTED → KILLED (2026-06-14)
> `ml-engineer` ran the kill-fast experiment on branch `experiment/intraday-v7-4features` (parity proven; honest gate harness `ml/experiments/v7_gate.py` reproduces the MANIFEST baseline to the digit). Adding `range_expansion`, `peer_gap_mean`, `peer_current_vs_open_mean`, `vix_proxy_relative` to SPY intraday **lowered** extreme-bucket accuracy (early 0.882→0.873, late 0.935→0.925); the grown high-confidence population traded at 67%/0% — net dilution. The cross-asset/vol signal is already priced into the existing 29 features on SPY (the liquid leader). KILL per the pre-registered trigger; QQQ/IWM skipped. Production untouched, nothing merged. **Do not re-run the 4-feature cross-asset bet.**

> ### ⛔ RESULT — M2 (regime-gating): TESTED → KILLED (2026-06-14)
> Branch `experiment/m2-regime-gating` (harness `ml/experiments/m2_regime_gate.py`, backtest-only, baseline reproduced to the digit). Suppressing extreme calls in chop+fear regimes (low `range_expansion` AND high `vix_proxy_relative`, thresholds tuned on train only) showed a headline +2 to +8pt accuracy on all 6 ticker/sessions — but **two falsification controls killed it**: (1) a regime-BLIND random-drop of the same count lands inside the regime gate's 95% band in 5/6 units (the "gain" is population shrinkage, not regime signal); (2) a plain higher-probability cutoff (no VIXY/range, no plumbing) does as well or better in 4/6 and beats the regime gate even on the one unit that beat the null (IWM-late). SPY-early also broke the ≥30-day floor. Genuine regime edge survived in ≤1 of 6 units, dominated by a dumber filter. KILL.
>
> ### 📌 LEAD SURFACED by the controls (not yet a proposal): **probability-cutoff recalibration**
> The M2 controls showed the real lever is simply *how selective the extreme cutoff is* (raise 0.75→higher = fewer, higher-conviction signals). This is a plumbing-free **configuration tradeoff along the existing accuracy/population curve — NOT new edge.** Worth a deliberate decision (what win-rate/volume point do we want?), but it does not add signal.
>
> ### Strategic read after M1 + M2 KILLs
> The existing 29-feature intraday models are strong (88–93%) and near the optimum for *additive/gating* tweaks — those just move along the accuracy/population curve. Only **new-signal** bets can raise the curve: **M3** (magnitude-conditional target — new label) and **M5** (minute microstructure — new data class; validate cheaply via an offline IC check before any plumbing). **Highest-leverage move overall: go live (R13) and prove the existing edge with real data — we have zero live data points, and an unproven 88% is worth more to validate than a backtested 90% is to chase.**

## Baseline to beat (MANIFEST.json, 2026-01-01..06-10 holdout)
- Intraday early extreme acc: SPY 0.882 / QQQ 0.897 / IWM 0.864 (pop 51–68 days)
- Intraday late extreme acc: ⚠️ **CORRECTED 2026-06-16** — the published SPY 0.935 / QQQ 0.923 / IWM 0.930 (pop 92–104) are **Target A (close-vs-open)**, but the late session **trades Target B (close-vs-11am)**. On the traded target (deployed models re-gated via the corrected `evaluate_intraday`, backtest 2026-01-01..06-10, NOT live): SPY **0.844** (pop 64, CI95 [0.750, 0.922]) / QQQ **0.812** (pop 69, CI95 [0.724, 0.899]) / IWM **0.870** (pop 69, CI95 [0.783, 0.942]) — all still clear the 0.80 gate. See `ARCHITECT_LOG.md` 2026-06-16 (architect ruling). `MANIFEST.json` still reports the Target-A figures and must be regenerated on next promotion.
- **Swing: ALL REJECTED** — `swing_v6` failed accuracy/population (5d extreme 0.44–0.71, CI low 0.28–0.55; 10d pop 10–23 < 30); `swing_v6_1` died on a train/serve parity break (11 features serving never computes).

## V6's defining gaps (where the next edge lives)
Zero cross-asset (SPY/QQQ/IWM modeled in isolation despite ~0.85 correlation + lead-lag); zero true microstructure (all hourly/daily aggregate — no intrabar shape, opening-drive, minute momentum); zero vol-of-vol / range expansion-contraction; zero relative-volume / VWAP-distance; zero VIX-proxy regime; weak seasonality (only is_monday/is_friday).

## Proposed features (ranked by impact ÷ effort)

**Tier A — cross-asset & vol-regime (highest leverage; reuses fetches training already does):**
- `peer_gap_mean`, `peer_current_vs_open_mean`, `relative_strength_vs_peers`, `cross_asset_aligned` — peer corroboration from the other two tickers (peer prior closes + today open + current-hour bars; leakage-clean).
- `vix_proxy_relative` (+ `vixy_gap`) — VIXY prior closes + today open only (never today h/l/c). Regime gate to purge false extremes. **Use ONE proxy (VIXY) in BOTH train and serve.**

**Tier B — vol/range/volume microstructure from hourly bars (no new data/plumbing):**
`range_expansion`, `vol_of_vol_5d`, `intrabar_momentum_consistency`, `opening_drive_quality`, `gap_fill_speed`, `position_in_5d_range` — all prior-daily + bars-so-far; trivial parity.

**Tier C — relative volume / VWAP (hourly trivial; minute version needs plumbing):**
`relative_volume`, `vwap_distance`, `volume_climax`.

**Tier D — session/seasonality (cheap interaction fuel):**
`time_of_day_bucket`, `month`/`is_opex_week`, `days_since_extreme_move`.

**Needs NEW data (flagged, not free):** true `I:VIX` term structure (paid; VIXY proxy covers most), options GEX/gamma (no source — vendor needed), market breadth (Polygon grouped-daily, heavy), futures ES/NQ (data plan). Not recommended for first cut.

**Parity note:** the intraday serving path (`get_v6_prediction`) receives hourly bars only — minute-derived (Tier C minute, M5) and peer/VIX features need a serving plumbing change (wire peer/VIXY/minute fetches into the intraday route) + matching training fetch.

## Proposed model plans
- **M1 — Cross-Asset Intraday V7:** retrain the *already-passing* intraday model + Tier A/B features + isotonic calibration. Lowest risk, highest impact ÷ effort.
- **M2 — Regime-gated extreme classifier:** suppress extremes in chop/high-VIX regimes; optimizes the exact gate metric. Validate backtest-only first (no retrain).
- **M3 — Magnitude-conditional target:** label = close finishes >+θ / <−θ with dead-band → more separable extremes. Risk: shrinks population under the 30-day floor.
- **M4 — Swing V7 (resurrection):** FIRST implement the 11 missing features in `calculate_swing_features` (parity by construction), then magnitude 3d/5d targets + calibration. **Honest risk: swing direction at 5–10d may have no edge (prior 0.44–0.71). Lowest-probability plan; gate it cheaply.**
- **M5 — Minute microstructure:** highest ceiling, highest plumbing cost (minute bars in trainer + serving + gate replay). Validate IC offline before funding.

## THE HIGHEST-LEVERAGE BET
Add **4 features** to the already-passing intraday model: `peer_current_vs_open_mean` (A2), `peer_gap_mean` (A1), `vix_proxy_relative` (A5), `range_expansion` (B1). Moves the metric two ways — corroboration *grows* the high-conf population on macro days; VIXY/range gating *purges* false extremes on chop days.

**Kill-fast experiment (one trainer run, no architecture change):**
1. ml-engineer adds the 4 features to `create_features` (`train_time_split.py`) AND identically to `build_v6_features` (`ml/server/v6/features.py`) — parity by construction — wiring peer-daily/hourly + VIXY-daily fetch into the intraday serving route.
2. Retrain intraday SPY/QQQ/IWM.
3. `promote_models.py --dry-run` (re-scores through the serving builder, day-block bootstrap).
4. **GREENLIGHT** if, on ≥2 of 3 tickers, extreme acc ≥ current MANIFEST AND population grows/holds ≥30. **KILL** if accuracy drops or population collapses (→ cross-asset already priced into existing features).

---

## [inventor 2026-07-14] P-C05-1: Forward-looking expected-move gate from prior-day VIX term structure (MAGNITUDE-ONLY; dollar translation of the existing V6 signal)

- Feature: prior-day-EOD slope_30d_3m / slope_3m_6m / vvix_ratio (all .shift(1); leak-safe for next-day open or 11:00 entry). Data: ml/experiments/.cache/vix_termstructure_v2.parquet (CBOE official, free, 2011+ joint span).
- NOT direction: 17-feature sweep killed direction outright (BH-FDR none, cross-ticker sign flips). This proposal targets the DOLLAR bottleneck only.
- Effect (BACKTEST, SPY n=3739, block-CI robust): partial |move| IC .18-.21 beyond vol5, .10-.12 beyond vol5+morning-range; regime medians contango 0.309% / neutral 0.532% / stress 0.966% straddle the ~0.40% 0DTE breakeven mid; direction up-rate flat across regimes (M2-safe by construction).
- Use: fire the V6 extreme-bucket 0DTE trade only in neutral/stress; stand down in deep contango (median move won't clear premium).
- Honest risks: (i) cannot raise accuracy; (ii) population-level — V6-conditional behavior unproven; (iii) incremental net dollars over a cheaper vol5-only gate UNMEASURED.
- Kill/confirm (routed to edge-prosecutor + options-economist): join prior-day regime onto V6 extreme-bucket signals (de-leaked WF preds + R13 live rows); per bin report extreme-bucket acc, median |move| given correct, net 0DTE P&L vs vol5-only gate vs no gate. KILL if neutral/stress doesn't lift net dollars above the vol5-only gate.
- Artifact: ml/experiments/INVENTOR_cycle05_termstructure_20260714.py

