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

All agents operate under the `docs/OFFICIAL/` hierarchy of truth: `SYSTEM_VISION.md` (P0, direction) → `TRADING_ENGINE_SPEC.md` (P1, runtime behavior — wins for safety) → `SPEC_TEST_TRACE.md` (P2, proof) → `AI_CHANGE_STANDARD.md` (P3, change protocol).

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
