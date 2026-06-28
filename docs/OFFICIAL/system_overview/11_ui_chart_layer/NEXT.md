# UI Chart Layer - Architectural Roadmap

## Purpose

This document describes structural improvements required for the ProfessionalChart component to achieve production-grade stability, performance, and feature completeness.

---

## Gap 1: Rendering Stability (Glitchy Behavior)

### Current State
The chart exhibits visual glitches during:
- Rapid pan/zoom gestures
- Window resize events
- Timeframe switching
- Data updates during active interaction

### Root Cause
1. Canvas redraws are not synchronized with requestAnimationFrame
2. State updates trigger multiple re-renders before settling
3. No debouncing on interaction events
4. Device pixel ratio handling inconsistent across browsers

### Required Improvement

```typescript
// 1. Use requestAnimationFrame for all canvas updates
const rafId = useRef<number>()
useEffect(() => {
  const draw = () => {
    // All canvas operations here
    rafId.current = requestAnimationFrame(draw)
  }
  rafId.current = requestAnimationFrame(draw)
  return () => cancelAnimationFrame(rafId.current!)
}, [dependencies])

// 2. Debounce resize events
const debouncedResize = useDebouncedCallback(handleResize, 100)

// 3. Use double-buffering for smooth transitions
// Draw to offscreen canvas, then copy to visible canvas
```

### Priority: P0 (Critical)

---

## Gap 2: ML Analysis Overlay

### Current State
V6 ML predictions are displayed in the Northstar panel but NOT on the chart itself. Users cannot see:
- Prediction direction (bullish/bearish) on the chart
- Confidence level visualization
- Historical prediction accuracy at similar points

### Why This Matters
Traders need to see predictions in context with price action. Separating predictions from the chart creates cognitive load and slows decision-making.

### Required Improvement

```
ML Overlay Components:
┌─────────────────────────────────────────────────────────────┐
│  1. Direction Banner (top of chart)                          │
│     ┌─────────────────────────────────────────────────┐     │
│     │  ▲ BULLISH 78% | Target B: Close > 11AM         │     │
│     └─────────────────────────────────────────────────┘     │
├─────────────────────────────────────────────────────────────┤
│  2. Prediction Zones (shaded regions)                        │
│     - Green zone above current price = bullish target        │
│     - Red zone below current price = bearish target          │
│     - Opacity indicates confidence level                     │
├─────────────────────────────────────────────────────────────┤
│  3. Historical Prediction Markers                            │
│     - Small icons at past prediction points                  │
│     - Green checkmark = correct prediction                   │
│     - Red X = incorrect prediction                           │
├─────────────────────────────────────────────────────────────┤
│  4. Session Divider Lines                                    │
│     - Vertical line at 11 AM (Target B reference)            │
│     - Vertical line at market open (Target A reference)      │
└─────────────────────────────────────────────────────────────┘
```

### New Props Required

```typescript
interface MLOverlayProps {
  v6Prediction?: {
    direction: 'BULLISH' | 'BEARISH' | 'NEUTRAL'
    probability_a: number  // Close vs Open
    probability_b: number  // Close vs 11AM
    confidence: number
  }
  showMLOverlay?: boolean
  showSessionLines?: boolean
  price11am?: number  // For Target B reference line
}
```

### Priority: P0 (Critical)

---

## Gap 3: Key Level Lines Enhancement

### Current State
Only `stopLoss`, `entryPoint`, and `targets` are drawn as horizontal lines. Missing:
- Recent high/low lines (currently only markers)
- Previous day high/low/close
- VWAP bands
- 11 AM price line for Target B

### Required Improvement

```typescript
interface KeyLevels {
  // Current props
  stopLoss?: number
  entryPoint?: number
  targets?: number[]

  // New props for complete Northstar integration
  recentHigh?: number       // 30-bar high - red dashed
  recentLow?: number        // 30-bar low - green dashed
  prevClose?: number        // Yesterday close - white dotted
  vwap?: number            // VWAP line - yellow
  vwapUpper?: number       // VWAP +1 std - yellow dashed
  vwapLower?: number       // VWAP -1 std - yellow dashed
  price11am?: number       // 11 AM price - cyan dotted
  todayOpen?: number       // Today's open - white solid
}
```

### Priority: P1 (High)

---

## Gap 4: Performance Optimization

### Current State
Chart slows down with:
- 500+ visible candles
- 50+ FVG patterns
- Frequent data updates (1s intervals)

### Root Cause
1. Full canvas redraw on every frame
2. FVG detection runs on every render
3. No virtualization of off-screen elements
4. No caching of computed values

### Required Improvement

```typescript
// 1. Dirty rectangle tracking - only redraw changed regions
interface DirtyRegion {
  x: number; y: number; width: number; height: number;
}
const dirtyRegions = useRef<DirtyRegion[]>([])

// 2. Memoize FVG detection
const fvgPatterns = useMemo(() => detectFvgPatterns(data), [data])

// 3. Canvas layer separation
// Layer 1: Static grid (rarely redraws)
// Layer 2: Candles (redraws on pan/zoom)
// Layer 3: Overlays (redraws on data update)
// Layer 4: Crosshair (redraws on mouse move)

// 4. Off-screen culling
const visibleCandles = data.slice(visibleRange.start, visibleRange.end)
```

### Priority: P1 (High)

---

## Gap 5: Replay Mode Chart Synchronization

### Current State
In Replay mode, the chart:
- Fetches all historical data then filters client-side
- Does not update as the time slider moves
- Key levels are for current time, not replay time

### Required Improvement

```typescript
// 1. Server-side filtering for replay data
// GET /api/v2/replay/bars?ticker=SPY&date=2025-12-30&time=14:30

// 2. Reactive chart updates
useEffect(() => {
  if (replayMode && replayTime) {
    fetchChartData(ticker, replayDate, replayTime)
  }
}, [replayTime])  // Update chart when slider moves

// 3. Time-synchronized key levels
// Key levels should be calculated as of replay time, not current time
```

### Priority: P1 (High)

---

## Gap 6: Accessibility

### Current State
Chart has no accessibility features:
- No keyboard navigation
- No screen reader support
- Color-only information (red/green candles)

### Required Improvement

```typescript
// 1. ARIA labels for chart container
<div role="img" aria-label="Candlestick chart for SPY showing price from $590 to $595">

// 2. Keyboard navigation
onKeyDown={(e) => {
  if (e.key === 'ArrowLeft') panLeft()
  if (e.key === 'ArrowRight') panRight()
  if (e.key === '+') zoomIn()
  if (e.key === '-') zoomOut()
}}

// 3. Pattern indicators beyond color
// Bullish: filled body + ▲ marker
// Bearish: hollow body + ▼ marker
```

### Priority: P3 (Low)

---

## Gap 7: Touch Support

### Current State
Touch interactions are not optimized:
- Pinch-to-zoom is jerky
- Pan gestures conflict with page scroll
- No touch-specific affordances

### Required Improvement

```typescript
// 1. Use touch events with proper handling
onTouchStart={(e) => {
  e.preventDefault()  // Prevent scroll
  if (e.touches.length === 2) startPinch(e)
  else startPan(e)
}}

// 2. Inertial scrolling
const velocity = useRef({ x: 0, y: 0 })
// Apply momentum after touch end

// 3. Touch-friendly hit targets
// Increase FVG dot click radius for touch
const touchRadius = 'ontouchstart' in window ? 30 : 15
```

### Priority: P2 (Medium)

---

## Gap 8: Durable Research-Lab Persistence

### Current State
The homepage research console writes markdown/text artifacts through `app/api/research-lab/route.ts`, scoped to the local `research-lab` directory. This supports local development and any Node host with a persistent writable filesystem.

### Required Improvement
Hosted production usage should persist research artifacts outside the deployed project filesystem.

```typescript
// Replace direct filesystem persistence with a durable adapter:
interface ResearchArtifactStore {
  list(): Promise<ResearchArtifactSummary[]>
  read(path: string): Promise<ResearchArtifact>
  write(path: string, content: string): Promise<ResearchArtifactSummary>
}

// Local adapter: research-lab folder
// Production adapter: database/object storage with auth + audit log
```

### Invariants
- Preserve read/write scope to research artifacts only.
- Preserve protected spec and model-artifact boundaries.
- Preserve deterministic artifact paths and auditability.
- Fail closed on missing auth, invalid path, oversized content, or storage failure.

### Tests to Add
- `test_research_lab_rejects_path_traversal`
- `test_research_lab_rejects_non_text_extension`
- `test_research_lab_writes_only_under_research_lab`
- `test_research_console_captures_prompt_as_active_test`

### Completion Criteria
- Production deploy persists research artifacts across deployments.
- Every write is tied to an authenticated user/session.
- Research artifacts are versioned or audit logged.
- The local filesystem adapter remains available for development.

### Priority: P0 (Critical for hosted multi-user use)

---

## Gap 9: Server-Side Realtime Backtest Worker

### Current State
The homepage presents the CLI-equivalent research path and a realtime backtest log area, but it intentionally does not expose browser-triggered shell access.

### Required Improvement
Add a server-side worker that can run only approved research/backtest jobs and stream progress logs to the UI.

```typescript
interface BacktestRunRequest {
  artifactPath: string
  scriptId: string // allowlisted, never raw shell input
}

interface BacktestRunEvent {
  runId: string
  phase: 'queued' | 'running' | 'completed' | 'failed'
  message: string
  artifactPath?: string
}
```

### Invariants
- Browser never sends arbitrary command strings.
- Worker receives only allowlisted `scriptId` values mapped server-side.
- All market-data/API/model secrets remain server-side.
- Backtest output is persisted as a research artifact before UI display is treated as evidence.
- Fail closed on invalid artifact path, invalid script id, missing auth, missing reCAPTCHA/session proof, or worker failure.

### Tests to Add
- `test_backtest_worker_rejects_unknown_script_id`
- `test_backtest_worker_rejects_path_traversal_artifact`
- `test_backtest_worker_streams_status_events`
- `test_backtest_worker_persists_output_artifact`

### Completion Criteria
- Homepage realtime panel streams live logs from an allowlisted run.
- The run writes a reproducible report under `research-lab/reports` or `research-lab/killed`.
- Findings are updated only after the run has a durable artifact and research-team verdict.

### Priority: P0 (Critical for exact hosted CLI parity)

---

## Gap 10: Durable Hosted Research Chat Storage

### Current State
`POST /api/research/chat` runs the research-team AI route server-side and persists a markdown transcript under `research-lab/active-tests`. This makes the local app functional and keeps AI/provider secrets out of the browser.

### Required Improvement
For hosted outside users, chat threads and research artifacts need durable database/object storage, authentication, and user/session ownership.

```typescript
interface ResearchThreadStore {
  createThread(userId: string, title: string): Promise<string>
  appendMessage(threadId: string, role: 'user' | 'assistant' | 'system', content: string): Promise<void>
  attachArtifact(threadId: string, artifactPath: string, content: string): Promise<void>
}
```

### Invariants
- AI provider credentials remain server-side.
- `research-lab/findings.md` remains the verdict surface, not the chat transcript.
- Thread storage must not permit writes to protected docs, model artifacts, or arbitrary filesystem paths.
- Fail closed on missing auth, missing reCAPTCHA/session proof, missing AI configuration, or storage failure.

### Tests to Add
- `test_research_chat_requires_prompt`
- `test_research_chat_does_not_return_provider_secrets`
- `test_research_chat_persists_thread_artifact`
- `test_research_chat_keeps_findings_separate`

### Completion Criteria
- Outside users can chat with the AI research route from Vercel.
- Threads survive deployments.
- Each thread is tied to a user/session and audit log.
- Findings updates happen through an explicit verdict workflow, not normal chat.

### Priority: P0 (Critical for hosted outside users)

---

## Priority Matrix

| Gap | Severity | Effort | Priority |
|-----|----------|--------|----------|
| Rendering Stability | Critical | Medium | P0 |
| ML Analysis Overlay | Critical | High | P0 |
| Key Level Lines Enhancement | High | Low | P1 |
| Performance Optimization | High | High | P1 |
| Replay Mode Synchronization | High | Medium | P1 |
| Accessibility | Low | Medium | P3 |
| Touch Support | Medium | Medium | P2 |
| Durable Research-Lab Persistence | Critical | Medium | P0 |
| Server-Side Realtime Backtest Worker | Critical | High | P0 |
| Durable Hosted Research Chat Storage | Critical | Medium | P0 |

---

## Implementation Order

1. **P0: Rendering Stability** - Fix the glitches first so other features work correctly
2. **P0: ML Analysis Overlay** - Core value proposition for traders
3. **P0: Durable Research-Lab Persistence** - Required before hosted multi-user research use
4. **P0: Server-Side Realtime Backtest Worker** - Required for exact hosted CLI parity
5. **P0: Durable Hosted Research Chat Storage** - Required for outside users
6. **P1: Key Level Lines** - Complete Northstar integration
7. **P1: Performance** - Enable larger datasets
8. **P1: Replay Sync** - Make replay mode fully functional
9. **P2: Touch Support** - Mobile/tablet users
10. **P3: Accessibility** - Compliance and inclusion

---

*This is an architectural roadmap, not a task list. Implementation details and timelines are not specified.*
