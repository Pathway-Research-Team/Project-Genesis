# Architect Loop Log

This file tracks all architect loop runs, their findings, and produced artifacts.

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
