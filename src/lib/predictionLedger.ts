/**
 * Live Prediction Ledger — shared helpers (council fix R13)
 *
 * Pure, side-effect-free logic for turning ML-server signals into ledger rows and
 * resolving their outcomes. Kept separate from the routes so the extreme-bucket
 * FILTER and row-MAPPING are unit-testable without a live ML server or DB.
 *
 * [database 2026-06-14] Ledger mapping/filter/resolution helpers (R13).
 * Reason: routes must stay thin; the honesty-critical logic lives here and is tested.
 * Revisit: stable unless signals.py changes its per-ticker shape or the bucket cutoffs move.
 */

// 3-tier ML server URL (mirrors app/api/v2/trading-directions/route.ts).
export const ML_SERVER_URL =
  process.env.ML_SERVER_URL ||
  process.env.NEXT_PUBLIC_ML_SERVER_URL ||
  'https://project-genesis-6roa.onrender.com'

export const POLYGON_API_KEY =
  process.env.POLYGON_API_KEY || process.env.NEXT_PUBLIC_POLYGON_API_KEY || ''

// Extreme-bucket cutoffs — the ONLY buckets we trade and therefore the only ones we log.
// Mirror ml/server/v6/predictions.py get_trading_action: prob >= 0.75 LONG, <= 0.25 SHORT.
export const EXTREME_LONG_THRESHOLD = 0.75
export const EXTREME_SHORT_THRESHOLD = 0.25

export const LEDGER_TIMEFRAME = 'intraday'

/** Per-ticker shape emitted by Flask /trading_directions when market is open (signals.py:114-129). */
export interface TradingDirectionTicker {
  action?: string
  active_target?: 'A' | 'B' | null
  probability?: number | null
  target_a_prob?: number | null
  target_b_prob?: number | null
  session?: 'early' | 'late' | null
  price_11am?: number | null
  today_open?: number | null
  bucket?: string | null
  reason?: string | null
}

export interface TradingDirectionsResponse {
  generated_at?: string | null
  market_open?: boolean
  current_hour?: number | null
  session?: 'early' | 'late' | null
  action?: string
  reason?: string
  tickers?: Record<string, TradingDirectionTicker>
}

/** A signal that passed the extreme-bucket filter and is ready to persist. */
export interface MappedLedgerSignal {
  ticker: string
  timeframe: string
  session: string
  predictedDirection: 'LONG' | 'SHORT'
  probability: number
  bucket: string
  referencePrice: number
  modelName: string
  modelSha256: string | null
}

/** True iff the active probability is in an extreme bucket we trade. */
export function isExtremeBucket(probability: number | null | undefined): boolean {
  if (typeof probability !== 'number' || Number.isNaN(probability)) return false
  return probability >= EXTREME_LONG_THRESHOLD || probability <= EXTREME_SHORT_THRESHOLD
}

/** LONG for the high extreme, SHORT for the low extreme, null if not extreme. */
export function directionFor(probability: number | null | undefined): 'LONG' | 'SHORT' | null {
  if (!isExtremeBucket(probability)) return null
  return (probability as number) >= EXTREME_LONG_THRESHOLD ? 'LONG' : 'SHORT'
}

/**
 * Reference price the outcome is measured against:
 *  - late session + price_11am present -> price_11am (Target B is measured from 11am)
 *  - otherwise -> today_open (Target A, early session)
 */
export function referencePriceFor(t: TradingDirectionTicker): number | null {
  if (t.session === 'late' && typeof t.price_11am === 'number') return t.price_11am
  if (typeof t.today_open === 'number') return t.today_open
  return null
}

/**
 * Map a per-ticker /trading_directions entry to a ledger signal IF it is extreme-bucket.
 * Returns null when: market-closed shape, missing probability, neutral bucket, or no
 * reference price. `shaByTicker` comes from /models (provenance tagging).
 */
export function mapToLedgerSignal(
  ticker: string,
  t: TradingDirectionTicker,
  shaByTicker: Record<string, string | null>
): MappedLedgerSignal | null {
  const probability = typeof t.probability === 'number' ? t.probability : null
  const direction = directionFor(probability)
  if (direction === null) return null // neutral / missing -> not logged

  const referencePrice = referencePriceFor(t)
  if (referencePrice === null) return null // cannot resolve later -> do not log

  const session = t.session ?? 'unknown'
  const upper = ticker.toUpperCase()

  return {
    ticker: upper,
    timeframe: LEDGER_TIMEFRAME,
    session,
    predictedDirection: direction,
    probability: probability as number,
    bucket: t.bucket ?? '',
    referencePrice,
    modelName: `${upper.toLowerCase()}_intraday_v6`,
    modelSha256: shaByTicker[upper] ?? null,
  }
}

/**
 * The ET trading day a signal applies to, as a date-only Date at UTC midnight.
 * Derived from the ML server's generated_at (already ET) so it matches the session.
 */
export function tradingDayFromGeneratedAt(generatedAtIso: string | null | undefined): Date {
  const d = generatedAtIso ? new Date(generatedAtIso) : new Date()
  // Convert to ET, then take the calendar date.
  const et = new Date(d.toLocaleString('en-US', { timeZone: 'America/New_York' }))
  return new Date(Date.UTC(et.getFullYear(), et.getMonth(), et.getDate()))
}

/** Format a Date as YYYY-MM-DD (used for Polygon open-close lookups). */
export function ymd(d: Date): string {
  return d.toISOString().slice(0, 10)
}

/**
 * Resolve realized direction from a close vs the reference price.
 * close > reference -> LONG was right's condition (price up); close < reference -> down.
 * Exactly equal is treated as the loss case for a LONG and a win for neither — caller decides;
 * here we return 'FLAT' so the route can choose policy.
 */
export function realizedDirection(referencePrice: number, close: number): 'LONG' | 'SHORT' | 'FLAT' {
  if (close > referencePrice) return 'LONG'
  if (close < referencePrice) return 'SHORT'
  return 'FLAT'
}

/** Fetch the serving sha256 per ticker from the ML /models endpoint (provenance). */
export async function fetchModelShas(): Promise<Record<string, string | null>> {
  const out: Record<string, string | null> = {}
  try {
    const res = await fetch(`${ML_SERVER_URL}/models`, { cache: 'no-store' })
    if (!res.ok) return out
    const data = await res.json()
    const models = data?.models ?? {}
    for (const [ticker, m] of Object.entries<any>(models)) {
      out[ticker.toUpperCase()] = m?.v6_accuracy?.sha256 ?? null
    }
  } catch {
    // provenance is best-effort; a missing sha256 must not block logging
  }
  return out
}

/** Fetch the realized daily close for a ticker on a given YYYY-MM-DD via Polygon. */
export async function fetchPolygonClose(ticker: string, date: string): Promise<number | null> {
  if (!POLYGON_API_KEY) return null
  try {
    const url = `https://api.polygon.io/v1/open-close/${ticker}/${date}?adjusted=true&apiKey=${POLYGON_API_KEY}`
    const res = await fetch(url, { cache: 'no-store' })
    if (!res.ok) return null
    const data = await res.json()
    return typeof data?.close === 'number' ? data.close : null
  } catch {
    return null
  }
}
