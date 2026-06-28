/**
 * Live Prediction Ledger — LOG route (council fix R13)
 * GET|POST /api/v2/predictions/log   (cron-triggered, market hours)
 *
 * Fetches current signals from the ML server (/trading_directions), filters to
 * EXTREME buckets (prob >= 0.75 LONG or <= 0.25 SHORT — the only buckets we trade),
 * tags each with the serving model sha256 (/models), and persists each as a NEW
 * prediction row at GENERATION time. Idempotent per (ticker, session, trading_day):
 * re-running within a session inserts nothing new. Outcomes are NEVER written here —
 * they are backfilled after close by /api/v2/predictions/backfill.
 *
 * [database 2026-06-14] Live ledger generation-time logger (R13).
 * Reason: served predictions were never recorded; this is the proof-of-record write path.
 * Revisit: stable unless signals.py per-ticker shape or bucket cutoffs change.
 */
import { NextResponse } from 'next/server'
import { predictionsRepo } from '@/repositories/predictionsRepository'
import {
  ML_SERVER_URL,
  decisionHourForSession,
  fetchModelShas,
  mapToLedgerSignal,
  tradingDayFromGeneratedAt,
  type TradingDirectionsResponse,
} from '@/lib/predictionLedger'

export const dynamic = 'force-dynamic'

async function handle() {
  // 1. Pull live signals.
  let directions: TradingDirectionsResponse
  try {
    const res = await fetch(`${ML_SERVER_URL}/trading_directions`, { cache: 'no-store' })
    if (!res.ok) {
      return NextResponse.json(
        { logged: 0, skipped: 0, reason: 'ml_error', status: res.status },
        { status: 502 }
      )
    }
    directions = await res.json()
  } catch (e) {
    return NextResponse.json(
      { logged: 0, skipped: 0, reason: 'ml_unavailable', details: e instanceof Error ? e.message : 'unknown' },
      { status: 503 }
    )
  }

  // 2. Market-closed shape -> nothing to log (honest no-op).
  if (!directions.market_open || !directions.tickers) {
    return NextResponse.json({
      logged: 0,
      skipped: 0,
      reason: directions.reason ?? 'market_closed',
      market_open: false,
    })
  }

  // 3. Provenance (best-effort) + trading day + poll hour (ET) for decision-bar alignment.
  const shaByTicker = await fetchModelShas()
  const tradingDay = tradingDayFromGeneratedAt(directions.generated_at)
  const generatedAt = directions.generated_at ? new Date(directions.generated_at) : new Date()
  // ET poll hour: prefer the server's current_hour; fall back to deriving it from generated_at.
  const currentHour =
    typeof directions.current_hour === 'number'
      ? directions.current_hour
      : new Date(
          generatedAt.toLocaleString('en-US', { timeZone: 'America/New_York' })
        ).getHours()

  // 4. Filter to extreme buckets, map, and upsert onto the canonical decision bar (DEFECT B).
  let logged = 0
  let skipped = 0
  const details: Array<Record<string, unknown>> = []

  for (const [ticker, td] of Object.entries(directions.tickers)) {
    const signal = mapToLedgerSignal(ticker, td, shaByTicker, currentHour)
    if (!signal) {
      skipped++
      details.push({ ticker, logged: false, reason: 'not_extreme_or_no_reference' })
      continue
    }

    const decisionHour = decisionHourForSession(signal.session)
    const inserted = await predictionsRepo.logLedgerSignal({
      ...signal,
      tradingDay,
      generatedAt,
      decisionHour,
    })

    if (inserted > 0) logged++
    else skipped++
    details.push({
      ticker: signal.ticker,
      logged: inserted > 0,
      // 'logged' now means inserted OR moved closer to the decision bar; 'unchanged' = no-op.
      reason: inserted > 0 ? 'logged' : 'unchanged',
      direction: signal.predictedDirection,
      probability: signal.probability,
      session: signal.session,
      captured_hour: signal.capturedHour,
      decision_hour: decisionHour,
      reference_price: signal.referencePrice,
      model_sha256: signal.modelSha256,
    })
  }

  return NextResponse.json({
    logged,
    skipped,
    market_open: true,
    trading_day: tradingDay.toISOString().slice(0, 10),
    session: directions.session ?? null,
    details,
  })
}

// [database 2026-06-14] Cron auth guard. Vercel auto-sends `Authorization: Bearer
// ${CRON_SECRET}` on cron invocations when CRON_SECRET is set; external callers
// without it get 401. This is a write route — only the scheduler may trigger it.
function requireCron(request: Request): NextResponse | null {
  const secret = process.env.CRON_SECRET
  if (secret && request.headers.get('authorization') !== `Bearer ${secret}`) {
    return NextResponse.json({ error: 'unauthorized' }, { status: 401 })
  }
  return null
}

export async function GET(request: Request) {
  return requireCron(request) ?? handle()
}

export async function POST(request: Request) {
  return requireCron(request) ?? handle()
}
