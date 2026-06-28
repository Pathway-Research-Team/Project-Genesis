/**
 * Dip-in-Uptrend swing tracker — shared route helpers (isolated live tracker).
 *
 * Side-effecting Polygon I/O + ET date helpers kept out of the routes so the routes stay thin
 * and the constants live in one place. Pure signal/bracket math is in src/lib/swingSignal.ts.
 *
 * COST is the LIVE round-trip cost the resolver subtracts from gross — 5bp (prosecutor-mandated
 * realistic cost), DELIBERATELY higher than the Python backtest's 2bp. The parity test compares
 * GROSS, so the cost difference never affects the bracket-mechanics proof.
 *
 * [backend 2026-06-16] Swing tracker Polygon + ET helpers + live cost floor (isolated).
 * Reason: routes need daily bars + today's open + an honest display floor without re-deriving them.
 * Revisit: stable unless Polygon endpoints or the live cost policy change.
 */
import { POLYGON_API_KEY } from '@/lib/predictionLedger'
import type { DailyBar } from '@/lib/swingSignal'

export const SWING_TICKERS = ['SPY', 'QQQ', 'IWM'] as const

/** LIVE round-trip transaction cost subtracted from gross at resolution (5bp). */
export const LIVE_COST = 0.0005

/**
 * Statistical-power floor (prosecutor's). Below this many RESOLVED swing signals we refuse to
 * show a percentage and render "building track record (N)" instead. Higher than the intraday
 * ledger's floor because a 10-day swing accrues far fewer, slower samples.
 */
export const SWING_MIN_N = 40

/** Format a Date as YYYY-MM-DD. */
export function ymd(d: Date): string {
  return d.toISOString().slice(0, 10)
}

/** Parse a YYYY-MM-DD string to a date-only Date at UTC midnight (Prisma @db.Date basis). */
export function dateOnlyUTC(ymdStr: string): Date {
  const [y, m, d] = ymdStr.split('-').map(Number)
  return new Date(Date.UTC(y, m - 1, d))
}

/** Current ET calendar date as YYYY-MM-DD (the "today" whose open we look for). */
export function todayET(): string {
  const now = new Date()
  const et = new Date(now.toLocaleString('en-US', { timeZone: 'America/New_York' }))
  return ymd(new Date(Date.UTC(et.getFullYear(), et.getMonth(), et.getDate())))
}

/** ET date `daysBack` calendar days before today, as YYYY-MM-DD (a generous fetch lower bound). */
export function etDateDaysBack(daysBack: number): string {
  const now = new Date()
  const et = new Date(now.toLocaleString('en-US', { timeZone: 'America/New_York' }))
  const base = new Date(Date.UTC(et.getFullYear(), et.getMonth(), et.getDate()))
  base.setUTCDate(base.getUTCDate() - daysBack)
  return ymd(base)
}

/**
 * Fetch ascending daily bars for `ticker` over [from, to] (inclusive, YYYY-MM-DD) via Polygon
 * aggregates — same endpoint/params the Python backtest uses (adjusted, sort=asc). Returns []
 * on missing key / non-ok / empty so the caller treats it as "no data" rather than guessing.
 */
export async function fetchDailyBars(
  ticker: string,
  from: string,
  to: string
): Promise<DailyBar[]> {
  if (!POLYGON_API_KEY) return []
  try {
    const url =
      `https://api.polygon.io/v2/aggs/ticker/${ticker}/range/1/day/${from}/${to}` +
      `?adjusted=true&sort=asc&limit=50000&apiKey=${POLYGON_API_KEY}`
    const res = await fetch(url, { cache: 'no-store' })
    if (!res.ok) return []
    const data = await res.json()
    const results = Array.isArray(data?.results) ? data.results : []
    return results
      .map((r: { t?: number; o?: number; h?: number; l?: number; c?: number }) => ({
        date: r.t != null ? ymd(new Date(r.t)) : '',
        open: r.o,
        high: r.h,
        low: r.l,
        close: r.c,
      }))
      .filter(
        (b: Partial<DailyBar>): b is DailyBar =>
          b.date !== '' &&
          typeof b.open === 'number' &&
          typeof b.high === 'number' &&
          typeof b.low === 'number' &&
          typeof b.close === 'number'
      )
  } catch {
    return []
  }
}

/** A single trading day's open from Polygon v1/open-close. null when not yet available. */
export async function fetchOpen(ticker: string, date: string): Promise<number | null> {
  if (!POLYGON_API_KEY) return null
  try {
    const url = `https://api.polygon.io/v1/open-close/${ticker}/${date}?adjusted=true&apiKey=${POLYGON_API_KEY}`
    const res = await fetch(url, { cache: 'no-store' })
    if (!res.ok) return null
    const data = await res.json()
    return typeof data?.open === 'number' ? data.open : null
  } catch {
    return null
  }
}
