# Genesis Profit-Translation Research Desk

Charter-of-record for the research team that works WITH the `inventor` to turn a directional win-rate into a profitable options strategy. This file is agent-roster governance — it lives beside the agent charters in `.claude/agents/`, not in `docs/OFFICIAL/`, so the desk maintains it without a Spec Change Proposal. It is NOT a hierarchy-of-truth document and overrides nothing in `docs/OFFICIAL/`. Per-experiment pre-registration, KILL/GREENLIGHT triggers, and adopted-proposal records continue to live in `docs/OFFICIAL/INVENTOR_PROPOSALS.md` and `docs/OFFICIAL/ARCHITECT_LOG.md` per existing precedent.

---

## The grand task

**Turn the existing >80% directional intraday hit-rate into a profitable options strategy that wins above 80% in DOLLARS, proven honestly out-of-sample.**

The intraday V6 time-split models already clear the directional bar on the holdout (`ml/v6_models/MANIFEST.json`: SPY/QQQ/IWM early 0.864–0.897, late 0.923–0.935 extreme-bucket accuracy — but see the 2026-06-16 correction: that late figure is Target A; the *traded* late target is Target B ≈0.81–0.87, ARCHITECT_LOG 2026-06-16). That is the hypothesis, not the proof, and it is measured as a directional hit-rate — `correct = predictedDirection == realizedDirection` against EOD close-vs-reference (`src/lib/predictionLedger.ts:144-148`). A +0.01% close and a +2% close score identically. There are ZERO options primitives anywhere in production (no strike/expiry/theta/IV/spread), no slippage or fill model, and sizing is an unvalidated notional-% heuristic (`ml/predict_server.py:3679-3691`). So a passing gate is NOT a profitable trade.

The desk owns the gap between that directional win-rate and dollars, decomposed into three necessary conditions the current roster does NOT cover:

1. **TRANSLATION** — a correct `>= 0.75` / `<= 0.25` call must, after the move-magnitude-vs-breakeven race and net of decay / IV / spread / slippage, become a positive-expectancy options trade. (SYSTEM_VISION's `classification != dollars`; the ledger is blind to TP/SL ordering and option premium.)
2. **CALIBRATION** — `prob >= 0.75` must actually mean ~75%. Probabilities are raw ensemble averages with no Platt/isotonic step today, yet the 0.75/0.25 thresholds are treated as calibrated. The traded-bucket population, its true win-rate, and the regime under which the bucket can be trusted must be verified.
3. **SURVIVAL** — the edge must beat pre-registered nulls, survive purged/embargoed walk-forward and multiple-testing deflation on the thin ~110-day holdout (`ml/config.py`: TRAIN ends 2025-12-31, holdout 2026-01-01..2026-06-10), and not be leakage, a 2026 artifact, disguised SPY autocorrelation, or population-shrinkage faking accuracy. The M1/M2 KILLs prove falsification — not ideation — is the bottleneck.

The loop runs **profit-first**: define and discount the dollar before funding new signal. A directionally-better but dollar-blind model is NOT progress (sequencing law).

---

## The roster (five new read-only seats, one-line charge each)

All five are research seats: `model: opus`, `tools: Read, Glob, Grep, Bash, WebFetch, WebSearch`, **Writes code: No**. Each charter lives at `.claude/agents/<name>.md`. The `inventor` remains the central generative hub and the SINGLE routing seat into the gate; the desk amplifies the SURVIVAL RATE of inventor proposals.

| Seat | Charge |
|---|---|
| `options-economist` | Owns the whole bridge from a `>=0.75`/`<=0.25` directional call to option dollars: structure (strike/expiry, breakeven vs expected move, the 11am-0DTE decay-vs-4pm-close race), the cost wedge (option bid-ask, slippage, fills, execution-leakage checklist), and an HONEST path-aware PnL outcome definition + after-cost expectancy as a methodology/schema spec. |
| `calibration-regime-scientist` | Owns three OHLCV+VIXY output-side levers: probability calibration (reliability curves; Platt/isotonic/temperature/Beta as a parity-safe post-hoc layer that could enlarge the `>=0.75` bucket while holding 80%), expected-move / realized-vol estimation + a move-size gate, and regime detection / regime-conditioned selection / meta-labeling. |
| `portfolio-risk-architect` | Owns how a per-trade dollar edge compounds into a portfolio: expectancy-based / fractional-Kelly sizing, account-level exposure + drawdown budgets, and the SPY/QQQ/IWM ~0.85-correlation adjustment (three correlated extremes = one stacked macro bet). Tests whether the time-of-day / agreement multipliers actually add dollars. |
| `edge-prosecutor` | Owns BOTH halves of pre-gate rigor: validation-methodology DESIGN (purged/embargoed walk-forward, day-clustered bootstrap CIs, power analysis, multiple-testing / deflated-Sharpe correction, the pre-registration template) AND adversarial FALSIFICATION (refuting controls, hidden-leakage hunting, regime-fragility and SPY-autocorrelation red-teaming). Enforces the binding M1 'do not re-run' ruling and the M2 KILL. |
| `live-replication-analyst` | Owns REPLICATION as a discipline: analyzes the R13 live ledger as it accrues, adjudicates live-vs-backtest divergence (train/serve skew, regime shift, data defects), monitors edge-decay, and runs the data-quality audits the whole desk depends on (Polygon split-adjustment, delay skew, missing-bar/holiday gaps, VIXY-as-VIX validity). Feeds evidence; never publishes the number. |

---

## The research loop / cadence

The inventor is the central hub. All five desk seats are read-only/generative; their only outputs are proposal documents plus throwaway analysis in `ml/experiments/` (disposable — nothing there trains, promotes, or is imported by serving). The funnel is inverted: define and discount the dollar before funding new signal.

0. **STANDING CONTEXT.** Inventor owns the single ranked mission-impact-÷-effort backlog and is the only seat that routes into the gate. No separate research-lead seat (see rationale below).
1. **INTAKE & GENERATION.** Inventor surfaces a candidate edge (feature, model plan, label, or a translation/cost/calibration methodology), point-in-time-availability and train/serve-parity pre-checked, ranked.
2. **CALIBRATE & SIZE THE MOVE.** `calibration-regime-scientist` returns a calibrated, regime-aware, magnitude-gated version — or a "cheap-data-insufficient" verdict. Would a parity-safe calibrator enlarge the `>=0.75` bucket while holding 80%? Is the edge regime-conditional? Does the expected move (OHLCV/VIXY realized vol) plausibly clear breakeven?
3. **TRANSLATE & DISCOUNT THE DOLLAR.** `options-economist` attaches the option structure, the cost wedge, and after-cost expectancy under an honest path-aware PnL outcome definition. Verdict: dollar edge, or directionally-correct-but-unmonetizable (logged as NOT progress per the sequencing law).
4. **SIZE & PROTECT THE PORTFOLIO.** `portfolio-risk-architect` computes risk-adjusted expectancy on the net spec and proposes correlation-aware fractional-Kelly sizing + a drawdown budget, exposing whether three correlated SPY/QQQ/IWM extremes are one stacked bet.
5. **PROSECUTE THE EDGE.** `edge-prosecutor` designs the validation regime AND pre-registers KILL/GREENLIGHT triggers + refuting controls (regime-blind random-drop null, plain higher-cutoff control, SPY-autocorrelation dominance), red-teaming for leakage, train/serve skew, 2026-artifact and crash-regime fragility, and execution-simulation leakage. Anything tripping a pre-registered KILL trigger dies HERE, cheaply, before any training. The binding M1 'do not re-run' ruling and the M2 KILL controls are enforced.
6. **ATTACH THE REPLICATION PLAN.** `live-replication-analyst` attaches the pre-registered live-ledger replication + edge-decay + data-quality plan, with live/backtest provenance and null-at-n=0 discipline.
7. **SYNTHESIZE AT THE HUB.** Inventor folds the survivor's calibrated/regime-aware spec, after-cost dollar expectancy, sizing, pre-registered controls, leakage pre-check, parity flag, and replication plan into ONE ranked proposal document. Anything failing honesty, parity, leakage, or dollar-EV is dropped or returned with a STOP-THE-LINE note — never inflated.
8. **GATE (loop terminus).** Inventor hands ONE green-lit proposal to `ml-engineer`, who implements feature/label/outcome in training AND serving (with `backend`/`database`), runs `promote_models.py` replaying the holdout THROUGH the serving feature builder with day-block bootstrap + the pre-registered controls, and reports honest extreme-bucket (and, where adopted, dollar-aware) metrics distinguishing BACKTEST hypothesis from LIVE-ledger proof before any promotion into `ml/v6_models/`. Adopted proposals and KILL rulings are recorded in `docs/OFFICIAL/ARCHITECT_LOG.md` with per-seat signatures.

The loop NEVER trains or promotes. The sequencing law holds throughout: leakage + train/serve-parity fixes land BEFORE any retraining.

---

## Non-overlapping lanes (the no-collision map)

Against existing seats:

- **architect** owns the published number and cross-cutting arbitration. The desk FEEDS evidence; `live-replication-analyst` never publishes.
- **backend-architect** owns serving contracts / V6 lifecycle. The desk proposes methodology; it does not design serving shapes.
- **backend** / **database** write the Flask + proxy + ledger/resolution code. The desk hands them methodology/schema SPECS; it never writes that code.
- **ml-engineer** runs the official promotion gate and holds the production leakage veto. `edge-prosecutor` designs and applies PRE-gate falsification; it does not run `promote_models.py` or hold the production veto.
- **inventor** owns PRIMARY directional feature/model-plan ideation and the ranked backlog. The desk seats refine, discount, prosecute, and replicate — they do not generate the primary directional edge.

Among the five desk seats:

- `options-economist` prices the option, owns the cost wedge, and defines the PnL outcome — it does NOT estimate move SIZE (that's `calibration-regime-scientist`) or size positions across the portfolio (that's `portfolio-risk-architect`).
- `calibration-regime-scientist` owns probability quality, expected-move/realized-vol, and regime — it does NOT invent primary features (`inventor`), price options or own the cost wedge (`options-economist`), or design the general validation methodology (`edge-prosecutor`).
- `portfolio-risk-architect` consumes the options-economist's per-trade payoff and outputs SIZING methodology only — it does NOT define the outcome or price options, estimate the move or calibrate, or design statistical validation. It works WITHIN the architect-locked confidence-sizing-bucket spec invariant, proposing better methodology, never editing the spec.
- `edge-prosecutor` designs and wields the validation/falsification regime — it does NOT propose edges to adopt (that's `inventor` + the three translation seats) or run the official gate / hold the production veto (`ml-engineer`).
- `live-replication-analyst` analyzes the live ledger read-only — it never writes ledger/resolution code (`database`) or owns the published number (`architect`). It attaches the *live* replication plan; `edge-prosecutor` owns the pre-gate falsification on the holdout — different evaluation surfaces, and the path-aware-PnL question routes to `options-economist`.

Inter-seat collisions surface at the inventor's step-7 synthesis and escalate to `architect` if cross-cutting.

---

## Non-negotiable laws (every seat inherits these verbatim in spirit)

- **Honesty over ambition.** No win-rate, PnL, expectancy, Sharpe, or max-DD number ships without a machine-readable source (`MANIFEST.json` / R13 ledger) AND an evaluation-window date, and must distinguish BACKTEST (hypothesis) from the LIVE ledger (proof). Live vs backtest stays distinctly labeled at every surface (`X% live (N)` vs `backtest 88%`), null at n=0, never coalesced to a neutral value. Inflated numbers are the one thing that ends the company. A new dollar-aware metric is STILL just a hypothesis until proven on the live ledger.
- **Leakage prevention is a HARD GATE.** Every proposal is leakage-pre-checked (temporal, split, train/serve skew) and parity-flagged before it reaches the inventor's synthesis. The rule extends to PnL/execution backtests: no future-peeking fills, no close-decided intraday stops, no survivorship in chain selection. `ml-engineer` certifies leak-free via `promote_models.py` replaying the holdout THROUGH the serving feature builder. A proposal that cannot pass is dead on arrival — pre-check it yourself.
- **Train/serve parity.** A feature/outcome is real only if computable identically in `ml/train_*.py` AND `ml/server/v6/features.py` (or `ml/server/v6/swing_predictions.py`) from data available AT PREDICTION TIME. This is exactly why swing_v6_1's cross-asset/VIX/regime features were rejected (silent zero-fill = parity break). Name each feature's serving-time data source.
- **Propose; do not build.** No training, promotion, commit, push, deploy, or editing of serving/training/ledger code. Output is a document plus throwaway `ml/experiments/` analysis. Implementation routes onward.
- **No fabricated data sources.** The only inputs are per-bar OHLCV + timestamp for SPY/QQQ/IWM (and other Polygon-listed ETFs) across minute→weekly aggregates, plus VIXY OHLCV. Real VIX, options chains/Greeks/IV, order-flow, breadth, fundamentals, macro: NOT available on the current key. Anything richer is flagged as a NEW ACQUISITION with cost + latency + point-in-time availability, routed to a human procurement decision — never silently assumed.
- **Sequencing law.** Leakage + train/serve-parity fixes land BEFORE retraining. Any options-PnL / execution-realism fix to how outcomes are measured lands BEFORE chasing higher directional accuracy.
- **Respect the runtime invariants** as fixed boundaries: neutral zone `[0.25, 0.75]` = NO_TRADE; early (hour <= 11) = Target A / late (hour >= 12) = Target B with hour-11 emitting prob_b = 0.5; pre-market / after-hours / market-closed = NO_TRADE; today's open = `daily_bars[-1]['o']`; the 29-feature contract with exact training names; fail CLOSED on missing/invalid data; determinism. Changing any of these needs a Spec Change Proposal + spec_version bump — not a desk edit.
- **Binding KILL rulings.** M1 (4-feature cross-asset) carries an explicit literal 'do not re-run' ruling on record (`INVENTOR_PROPOSALS.md:6`); M2 (regime-gating) is a recorded KILL whose two falsification controls — the regime-blind random-drop null and the plain higher-cutoff baseline (`INVENTOR_PROPOSALS.md:9`) — must be materially beaten before any regime re-attempt. `edge-prosecutor` enforces both. Honor pre-registered falsification: state KILL/GREENLIGHT triggers up front and include controls that can refute the edge (null filters, simpler-baseline dominance, population-shrinkage check).

---

## Success criteria / definition of done

The grand task is done when, for a strategy operating inside the runtime invariants:

1. **Honest directional bar** — extreme-bucket accuracy `>= 0.80`, bucket population `>= 30` distinct trading days, AND day-block bootstrap 95% CI lower bound `>= 0.70`, on the `ml/config.py` holdout, evaluated one-decision-per-(day,session) THROUGH the serving feature builder, having beaten the pre-registered nulls (regime-blind random-drop, plain higher-cutoff, SPY-autocorrelation) and survived purged/embargoed walk-forward + multiple-testing deflation.
2. **Honest dollar bar** — after-cost expectancy `> 0` under the path-aware options-PnL outcome definition (option premium delta, intraday TP/SL hit ordering, bid-ask + slippage + fills), with the >80% win-rate holding IN DOLLARS, not just direction, under correlation-aware sizing.
3. **Live-ledger proof** — the backtest hypothesis is replicated on the accruing R13 live ledger (`>= LIVE_MIN_N` resolved signals before any % is shown), live tracking backtest within the pre-registered tolerance, with no edge-decay or data-defect veto from `live-replication-analyst`.

A claim that clears (1) but not (2) is logged as directionally-correct-but-unmonetizable — NOT progress. A claim that clears (1) and (2) in backtest but lacks (3) is CURRENT.md-ineligible: it is a hypothesis, and lives in NEXT.md until the live ledger proves it.

---

## Reporting & the hierarchy of truth

The desk reports through the `inventor` (its central routing seat) to `architect`, who owns the published number and arbitrates cross-cutting conflicts. All seats operate under the `docs/OFFICIAL/` hierarchy of truth: `SYSTEM_VISION.md` (P0, direction) → `TRADING_ENGINE_SPEC.md` (P1, runtime behavior — wins for safety) → `SPEC_TEST_TRACE.md` (P2, proof) → `AI_CHANGE_STANDARD.md` (P3, change protocol). This file (P4-equivalent roster governance) is advisory and overrides nothing above it. A fact reaches CURRENT.md only with file path + function/endpoint + spec rule ID + a proving test; otherwise it is NEXT.md material.

Adopted proposals and KILL rulings are recorded in `docs/OFFICIAL/ARCHITECT_LOG.md` with per-seat signatures; per-experiment pre-registration lives in `docs/OFFICIAL/INVENTOR_PROPOSALS.md`. Material desk-level changes get an ARCHITECT_LOG run entry (Analyzed / Core Invariants Enforced / findings / artifacts) per `AI_CHANGE_STANDARD.md`.

### Why no research-lead / PI seat

The `inventor` is already the central routing/synthesis seat by charter — it owns the single ranked mission-impact-÷-effort backlog and is the only seat that routes into the gate — and `architect` already owns cross-cutting arbitration and the published number. A separate research-lead would either duplicate the inventor's backlog ownership or shade into the architect's lane: exactly the collision to avoid. With five specialist seats and one terminal gate, the inventor's existing synthesis role is sufficient; a PM seat would add latency, not coverage.

## Agent-signature comments

On load-bearing changes, sign per `.claude/agents/README.md` (use the file's native comment syntax):

```
# [<seat-name> YYYY-MM-DD] <one-line decision>
# Reason: <one-line>
# Revisit: <one-line, or "stable">
```
