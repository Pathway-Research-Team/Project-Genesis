# Inventor Proposals — Features & Model Plans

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
- Intraday late extreme acc: SPY 0.935 / QQQ 0.923 / IWM 0.930 (pop 92–104 days)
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
