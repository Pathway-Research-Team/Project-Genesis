/**
 * Dip-in-Uptrend swing signal — pure, leakage-safe math.
 *
 * A faithful TypeScript port of the validated Python backtest the live tracker forward-tests:
 *   - indicators:  ml/experiments/confluence/indicators.py  (atr / SMA / z20)
 *   - bracket:     ml/experiments/confluence/engine.py       (label_forward, direction='long')
 *
 * EVERYTHING here is leakage-safe: indicators at the last completed bar T use ONLY bars <= T,
 * and the bracket replay consumes ONLY the entry bar onward (T+1..T+H). No function fabricates a
 * value — when there is not enough history to compute an indicator it returns null, and the route
 * declines to signal rather than guess.
 *
 * COST is deliberately NOT applied here. replayBracket returns the GROSS return; the resolve route
 * subtracts the live 5bp round-trip so the bracket mechanics stay identical to the Python (which
 * uses 2bp) and parity can be asserted on gross + exit_reason + exit_price.
 *
 * [backend 2026-06-16] Pure swing-signal indicators + bracket replay (isolated live tracker).
 * Reason: the live swing tracker must reproduce the Python backtest's signal + exit EXACTLY,
 *   so the win-rate it accrues is the same setup the backtest validated — not a re-derivation.
 * Revisit: stable unless ml/experiments/confluence engine.py / indicators.py change.
 */

/** A single daily OHLC bar. `date` is YYYY-MM-DD (ET trading day, Polygon `sort=asc`). */
export interface DailyBar {
  date: string
  open: number
  high: number
  low: number
  close: number
}

/** The signal rule constants — match ml/experiments/confluence/engine.py exactly. */
export const RULE_VERSION = 'dip_uptrend_v1'
export const HORIZON_DAYS = 10
export const TP_ATR = 0.5 // target = entry + 0.5 * ATR14_T
export const SL_ATR = 2.0 // stop   = entry - 2.0 * ATR14_T
export const SMA200_WINDOW = 200
export const SMA20_WINDOW = 20
export const ATR_WINDOW = 14
export const Z20_THRESHOLD = -2 // z20_T < -2

/** Indicators at the last completed daily bar T. null fields where history is insufficient. */
export interface IndicatorsAtLastBar {
  close: number
  sma200: number | null
  sma20: number | null
  std20: number | null
  z20: number | null
  atr14: number | null
}

/** Simple moving average of the last `window` closes ending at the final bar. */
function smaLast(closes: number[], window: number): number | null {
  if (closes.length < window) return null
  let sum = 0
  for (let i = closes.length - window; i < closes.length; i++) sum += closes[i]
  return sum / window
}

/**
 * Population standard deviation (ddof=0) of the last `window` closes — matches
 * pandas .rolling(window).std(ddof=0) used for z20 in indicators.py:116.
 */
function stdLastPopulation(closes: number[], window: number): number | null {
  if (closes.length < window) return null
  const slice = closes.slice(closes.length - window)
  const mean = slice.reduce((a, b) => a + b, 0) / window
  let acc = 0
  for (const c of slice) acc += (c - mean) * (c - mean)
  return Math.sqrt(acc / window) // ddof=0 -> divide by N
}

/**
 * Wilder's RMA of True Range over `n` bars at the final bar (= ATR14_T).
 * Mirrors indicators.py atr(): TR = max(H-L, |H-prevC|, |L-prevC|); RMA via
 * ewm(alpha=1/n, adjust=False, min_periods=n). With adjust=False and min_periods=n the
 * pandas recursion is: the seed at the first valid index is the simple mean of the first n
 * TR values, then RMA_t = RMA_{t-1} + alpha*(TR_t - RMA_{t-1}). We reproduce that recursion
 * exactly so ATR14 is bit-for-bit comparable to the Python.
 *
 * NOTE: TR[0] is NaN in pandas (no prior close); the ewm therefore consumes TR[1..] and needs
 * n valid TR values, i.e. n+1 bars total, before producing a number. Returns null otherwise.
 */
function atrWilderLast(bars: DailyBar[], n: number): number | null {
  if (bars.length < n + 1) return null

  // True Range from bar index 1 onward (bar 0 has no prior close -> TR undefined, like pandas NaN).
  const tr: number[] = []
  for (let i = 1; i < bars.length; i++) {
    const h = bars[i].high
    const l = bars[i].low
    const pc = bars[i - 1].close
    tr.push(Math.max(h - l, Math.abs(h - pc), Math.abs(l - pc)))
  }
  if (tr.length < n) return null

  const alpha = 1 / n
  // Seed: simple mean of the first n TR values (pandas ewm adjust=False, min_periods=n seed).
  let rma = 0
  for (let i = 0; i < n; i++) rma += tr[i]
  rma /= n
  // Recurse forward over the remaining TR values.
  for (let i = n; i < tr.length; i++) {
    rma = rma + alpha * (tr[i] - rma)
  }
  return rma
}

/**
 * Compute the dip-in-uptrend indicators at the LAST completed bar in `dailyBars`.
 * `dailyBars` must be ascending by date and end at T (the prior completed day). All
 * indicators use only bars <= T. Returns null fields when history is too short to be honest.
 */
export function computeIndicatorsAtLastBar(dailyBars: DailyBar[]): IndicatorsAtLastBar | null {
  if (!dailyBars || dailyBars.length === 0) return null
  const closes = dailyBars.map(b => b.close)
  const close = closes[closes.length - 1]

  const sma200 = smaLast(closes, SMA200_WINDOW)
  const sma20 = smaLast(closes, SMA20_WINDOW)
  const std20 = stdLastPopulation(closes, SMA20_WINDOW)
  const z20 =
    sma20 != null && std20 != null && std20 !== 0 ? (close - sma20) / std20 : null
  const atr14 = atrWilderLast(dailyBars, ATR_WINDOW)

  return { close, sma200, sma20, std20, z20, atr14 }
}

/**
 * ENTRY predicate at T: Close_T > SMA200_T AND z20_T < -2.
 * Returns false (never throws) if any required indicator is unavailable — no signal on thin data.
 */
export function signalFires(ind: IndicatorsAtLastBar | null): boolean {
  if (!ind) return false
  if (ind.sma200 == null || ind.z20 == null) return false
  return ind.close > ind.sma200 && ind.z20 < Z20_THRESHOLD
}

/** Result of replaying the touch bracket. grossReturn excludes COST (route applies it). */
export interface BracketResult {
  exitDate: string
  exitPrice: number
  exitReason: 'target' | 'stop' | 'time'
  grossReturn: number
}

/**
 * Replay the long touch-bracket over up to `horizon` trading days starting at the entry bar.
 *
 * `dailyBarsFromEntry` is the chronological list of bars beginning at the ENTRY bar (T+1) — i.e.
 * bars[0] is the entry day. `entryPrice` is bars[0].open (the fill), `atr` is ATR14 at T.
 * target = entry + TP_ATR*atr (above); stop = entry - SL_ATR*atr (below).
 *
 * Scan rule per bar (mirrors engine.py label_forward, direction='long'):
 *   1. gap-through stop:   open <= stop                -> exit at open, 'stop'
 *   2. same-bar tie:       low <= stop AND high >= tgt -> exit at stop (STOP-first), 'stop'
 *   3. stop touched:       low <= stop                 -> exit at stop, 'stop'
 *   4. gap-through target: open >= tgt                 -> exit at open, 'target'
 *   5. target touched:     high >= tgt                 -> exit at tgt,  'target'
 * If no bar within `horizon` triggers -> time-exit at the CLOSE of the last scanned bar, 'time'.
 *
 * Returns null if there is not even one bar to evaluate (no entry day available yet). The caller
 * decides terminality: a 'time' result is only authoritative once `horizon` bars have actually
 * elapsed — with fewer bars present this returns 'time' on the last available bar, which the
 * resolve route treats as "still open" until the full window exists.
 */
export function replayBracket(
  entryPrice: number,
  atr: number,
  dailyBarsFromEntry: DailyBar[],
  horizon: number = HORIZON_DAYS
): BracketResult | null {
  if (!dailyBarsFromEntry || dailyBarsFromEntry.length === 0) return null

  const target = entryPrice + TP_ATR * atr
  const stop = entryPrice - SL_ATR * atr
  const last = Math.min(horizon, dailyBarsFromEntry.length) // bars to scan (entry day inclusive)

  for (let j = 0; j < last; j++) {
    const bar = dailyBarsFromEntry[j]
    const { open: o, high: h, low: l } = bar

    if (o <= stop) return finalize(bar, o, 'stop', entryPrice) // gap-through stop
    if (l <= stop && h >= target) return finalize(bar, stop, 'stop', entryPrice) // tie -> stop
    if (l <= stop) return finalize(bar, stop, 'stop', entryPrice)
    if (o >= target) return finalize(bar, o, 'target', entryPrice) // gap-through target
    if (h >= target) return finalize(bar, target, 'target', entryPrice)
  }

  // No touch within the scanned window -> time exit at the close of the last scanned bar.
  const lastBar = dailyBarsFromEntry[last - 1]
  return finalize(lastBar, lastBar.close, 'time', entryPrice)
}

function finalize(
  bar: DailyBar,
  exitPrice: number,
  exitReason: 'target' | 'stop' | 'time',
  entryPrice: number
): BracketResult {
  return {
    exitDate: bar.date,
    exitPrice,
    exitReason,
    grossReturn: (exitPrice - entryPrice) / entryPrice, // long; COST applied by caller
  }
}
