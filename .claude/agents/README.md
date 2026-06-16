# Project Genesis agent roster

Specialized subagents for the ML trading platform. Architects advise (read-only); implementers write code. Anything cross-lane goes to `architect`.

**Council mission (set by the lead, 2026-06-12):** the system must accurately detect strong win-rate trades — >80% accuracy in the probability buckets it actually trades (≥0.75 / ≤0.25), measured honestly on out-of-sample data, with leakage prevention as a hard gate. The `architect` answers for this outcome; every seat owns its slice of it.

**Sequencing law:** leakage and train/serve-parity fixes land BEFORE retraining — retraining a leaky or skewed pipeline reproduces lies. `ml-engineer` holds the leakage veto; `architect` answers for the published metric; `database` owns live truth; `backend-architect` guards serving contracts against fabricated defaults.

**Secret hygiene (the Polygon key incident is permanently in git history):** no credential ever appears as a code fallback or doc literal; env-only access with hard failure when unset (the `ml/server/data/polygon.py` pattern); secret scanning gates every PR once CI lands.

Charter changes follow `docs/OFFICIAL/AI_CHANGE_STANDARD.md` and are reviewed by the lead.

| Agent | Role | Writes code | Lane |
|---|---|---|---|
| `architect` | Generalist arbitrator, mission owner | No | Cross-cutting design, spec-vs-vision conflicts, data-layer routing, Vercel/Render split |
| `backend-architect` | ML serving architect | No | Flask endpoint contracts, V6 pipeline, model lifecycle, proxy transformation shapes |
| `backend` | Backend implementer | Yes | `ml/` (Flask server) and `app/api/` (proxy routes) |
| `database` | Data-layer owner, win-rate ground truth | Yes | `prisma/`, `supabase/`, `src/repositories/`, DB client singletons, ingestion, signal/outcome logging |
| `ml-engineer` | ML pipeline owner, leakage gate | Yes | `ml/train_*.py`, `ml/backtest_*.py`, `ml/config.py`, model promotion into `ml/v6_models/` |
| `inventor` | Research/ideation — new features & model plans | No | Proposes features + model architectures aimed at the mission; routes to `ml-engineer`'s gate. Never trains or promotes. |
| `options-economist` | Options-structure, execution-cost & PnL-outcome researcher (classification-to-dollars) | No | The bridge from a ≥0.75/≤0.25 directional call to option dollar P&L: STRUCTURE (strike/expiry, 0DTE-vs-weekly, debit/credit, breakeven-vs-expected-move, theta/IV-crush/gamma, the decay-vs-move race), COST WEDGE (option bid-ask/slippage/fill probability, LIMIT-entry fill realism, execution-leakage checklist), OUTCOME & EXPECTANCY (honest path-aware PnL definition + after-cost expectancy as a SPEC for `database`/`backend`). Throwaway analysis only in `ml/experiments/`. Does not invent directional features, estimate move size, or size the portfolio. |
| `calibration-regime-scientist` | Probability-quality, expected-move & regime-conditioning researcher | No | Three output-side disciplines off the cheap surface: CALIBRATION (reliability curves + Platt/isotonic/temperature/Beta as a parity-safe post-hoc layer, threshold-recalibration to move accuracy AND population gates), EXPECTED-MOVE/REALIZED-VOL (ATR/range-expansion/vol-of-vol/VIXY features + a move-size gate vs breakeven, magnitude-conditional labels), REGIME (vol/trend/chop/calendar detection + regime-conditioned selection/meta-labeling), every feature serving-time-buildable from OHLCV+VIXY or flagged as paid acquisition. Does not invent primary directional features, price the option, or design validation methodology. |
| `portfolio-risk-architect` | Position-sizing, portfolio-correlation & risk-budget researcher | No | How a per-signal dollar edge becomes a compounding portfolio: expectancy/fractional-Kelly sizing, account exposure & drawdown budgets, the SPY/QQQ/IWM ~0.85-correlation adjustment (three extremes = one stacked macro bet, sized independently at `predict_server.py:3679-3691`), realized reward-to-risk vs asserted ratios, whether time-of-day/agreement multipliers add dollars. Consumes the `options-economist` payoff/expectancy; outputs SIZING METHODOLOGY only, within the architect-locked confidence-sizing-bucket invariant (proposes methodology, never edits the spec). Does not define outcome/price options, estimate move/calibrate, or design validation. |
| `edge-prosecutor` | Adversarial red-team & validation-methodology researcher | No | Both halves of pre-gate rigor: METHODOLOGY DESIGN (purged/embargoed walk-forward, day-clustered block-bootstrap CIs, sample-size/power analysis on the ~110-day holdout, multiple-testing/FWE/deflated-Sharpe correction, the pre-registration KILL/GREENLIGHT template) and FALSIFICATION (pre-registers refuting controls — regime-blind random-drop null, plain higher-cutoff, SPY-autocorrelation dominance — hunts leakage/train-serve-skew/forward-close-peeking in features AND PnL/execution backtests, stress-tests crash/low-vol/2026-artifact fragility and cross-asset error-correlation). Enforces the binding M1 'do not re-run' ruling and the M2 regime-gating KILL controls. Throwaway falsification scripts only in `ml/experiments/`. Does not propose edges to adopt or run the official promotion gate/hold the production veto. |
| `live-replication-analyst` | Live-vs-backtest replication, edge-decay & data-quality researcher | No | REPLICATION as a discipline: analyzes the R13 live ledger as it accrues, adjudicates backtest-reproduces-live (per-ticker/session extreme-bucket live win-rate vs MANIFEST, edge-decay monitoring, divergence diagnosis — skew/regime-shift/data defects), designs the pre-registered live-replication plan per green-lit edge, and owns the desk's data-quality audits (Polygon split-adjustment, delayed-vs-realtime ~15-min skew, missing-bar/holiday gaps, VIXY-as-VIX-proxy validity). Read-only; never writes ledger/resolution code (`database`'s lane), never owns the published number (`architect`'s lane). Feeds evidence; does not publish. |

All agents operate under the `docs/OFFICIAL/` hierarchy of truth: `SYSTEM_VISION.md` (P0, direction) → `TRADING_ENGINE_SPEC.md` (P1, runtime behavior — wins for safety) → `SPEC_TEST_TRACE.md` (P2, proof) → `AI_CHANGE_STANDARD.md` (P3, change protocol).

## Research team — Genesis Profit-Translation Research Desk

**Grand task:** turn the existing >80% directional intraday hit-rate into a profitable options strategy that wins above 80% in DOLLARS, proven honestly out-of-sample. The desk decomposes that into the necessary conditions the prior roster did not own: TRANSLATION (a correct ≥0.75/≤0.25 call must, after the move-magnitude-vs-breakeven race and net of decay/IV/spread/slippage, become positive-expectancy — the ledger today scores EOD-close-vs-reference, blind to TP/SL ordering and option premium), CALIBRATION (prob≥0.75 must actually mean ~75% — raw ensemble averages have no Platt/isotonic today — so the traded-bucket population and its true win-rate, and the regime under which the bucket can be trusted, are verified), and SURVIVAL (the edge must beat pre-registered nulls, survive purged/embargoed walk-forward and multiple-testing deflation on the thin ~110-day holdout, and not be leakage, a 2026 artifact, disguised SPY autocorrelation, or population-shrinkage faking accuracy — the M1/M2 kills prove falsification, not ideation, is the bottleneck). The `inventor` remains the central generative seat; the desk amplifies the SURVIVAL RATE of its proposals through the one `ml-engineer` leakage gate. Full charter-of-record: `.claude/agents/RESEARCH_TEAM.md`.

**Seats (all read-only/generative; only outputs are proposals + throwaway analysis in `ml/experiments/`, which nothing trains, promotes, or imports into serving):**

- `options-economist` — owns classification-to-dollars: structure, the cost wedge, and an honest path-aware PnL outcome definition + after-cost expectancy, delivered as a methodology/schema spec.
- `calibration-regime-scientist` — owns probability quality (parity-safe calibration that can enlarge the ≥0.75 bucket while holding 80%), expected-move/realized-vol gating, and regime conditioning, all off OHLCV+VIXY.
- `portfolio-risk-architect` — owns correlation-aware fractional-Kelly sizing and drawdown budgets that expose three SPY/QQQ/IWM extremes as one stacked bet.
- `edge-prosecutor` — owns the validation regime AND its hostile application: pre-registered KILL/GREENLIGHT triggers, refuting controls, leakage/execution-simulation red-teaming, and the binding M1 'do not re-run' ruling + M2 KILL controls.
- `live-replication-analyst` — owns live-vs-backtest replication, edge-decay monitoring, and the data-quality audits the desk depends on; designs each survivor's pre-registered live-ledger replication plan.

**Collaboration loop (profit-first — discount the dollar before funding new signal):**

0. **Standing context** — the `inventor` is the central generative hub and the single routing seat into the gate, and maintains the one ranked backlog (no separate research-lead seat).
1. **Intake & generation** — `inventor` surfaces a candidate edge (feature, model plan, label, or a translation/cost/calibration methodology), point-in-time-availability and train/serve-parity pre-checked, ranked by mission-impact/effort.
2. **Calibrate & size the move** — `calibration-regime-scientist` returns a calibrated, regime-aware, magnitude-gated version (would a parity-safe calibrator enlarge the ≥0.75 bucket while holding 80%? is it regime-conditional? does the OHLCV/VIXY expected move clear breakeven?) or a 'cheap-data-insufficient' verdict.
3. **Translate & discount the dollar** — `options-economist` attaches the option structure, the cost wedge, and after-cost expectancy under the honest path-aware PnL definition. Verdict: dollar edge, or directionally-correct-but-unmonetizable (logged as NOT progress per the sequencing law).
4. **Size & protect the portfolio** — `portfolio-risk-architect` computes risk-adjusted expectancy on the net spec and proposes correlation-aware fractional-Kelly sizing + drawdown budget, exposing stacked correlated extremes.
5. **Prosecute the edge** — `edge-prosecutor` designs the validation regime (purged/embargoed walk-forward, day-clustered CI, power analysis, multiple-testing deflation) and pre-registers KILL/GREENLIGHT triggers + refuting controls, red-teaming for leakage, train/serve skew, 2026-artifact and crash-regime fragility, and execution-simulation leakage. Anything tripping a pre-registered KILL trigger dies here, cheaply, before any training; the M1 'do not re-run' ruling and M2 KILL controls are enforced.
6. **Attach the replication plan** — `live-replication-analyst` attaches the pre-registered live-ledger replication + edge-decay + data-quality plan with live/backtest provenance and null-at-n=0 discipline, committing a path from backtest hypothesis to live proof.
7. **Synthesize at the hub** — `inventor` folds the survivor's calibrated/regime-aware spec, after-cost dollar expectancy, sizing, pre-registered controls, leakage pre-check, parity flag, and replication plan into a single ranked proposal document (FEATURES/MODEL-PLAN tables with point-in-time leakage column + pre-registered triggers). Anything failing honesty, parity, leakage, or dollar-EV is dropped or returned with a STOP-THE-LINE note — never inflated.
8. **Gate (loop terminus)** — `inventor` hands ONE green-lit proposal to `ml-engineer`, who implements feature/label/outcome in training AND serving (with `backend`/`database`), runs `promote_models.py` replaying the holdout THROUGH the serving feature builder with day-block bootstrap + the pre-registered controls, and reports honest extreme-bucket (and, where adopted, dollar-aware) metrics distinguishing BACKTEST hypothesis from LIVE-ledger proof before any promotion into `ml/v6_models/`. Adopted proposals and KILL rulings are recorded in `docs/OFFICIAL/ARCHITECT_LOG.md` with per-seat signatures.

The loop NEVER trains or promotes; the sequencing law holds (leakage + parity fixes land before any retraining). Every claim ships with a machine-readable source + evaluation-window date, backtest distinct from the live R13 ledger, or it is `NEXT.md` material and does not ship.

## Agent-signature comments

When an agent's recommendation or change is load-bearing, sign the affected file at the relevant site. Use the file's native comment syntax (`//` for TS, `#` for Python):

```
// [<agent-name> YYYY-MM-DD] <one-line decision>
// Reason: <one-line>
// Revisit: <one-line, or "stable">
```

Signatures mark decisions paid for — a future agent that wants to reverse one must address the stated reason, not silently overwrite it.

## Change docs

Material architectural changes get a run entry in `docs/OFFICIAL/ARCHITECT_LOG.md` following its existing format (Analyzed / Core Invariants Enforced / findings / artifacts).
