/**
 * Live Prediction Ledger — BACKFILL route (council fix R13)
 * GET|POST /api/v2/predictions/backfill   (cron-triggered, after close)
 *
 * For every UNRESOLVED live ledger row (today + any prior), fetches the realized
 * daily close from Polygon and resolves the outcome: actual_direction (close vs
 * reference_price), correct, accuracy, resolved_price, resolved_at. This is the ONLY
 * place outcomes are written — never in the same write as generation, so no leakage.
 *
 * [database 2026-06-14] Live ledger close-time outcome backfiller (R13).
 * Reason: a prediction is only proof once reality is recorded against it.
 * Revisit: stable unless the reference-price/outcome policy changes.
 *
 * [database 2026-06-16] DEFECT C fence (R13.1): before resolving, check for a corporate
 * split in (tradingDay, today]. The reference_price is RAW (tradingDay basis) but the close
 * is fetched ADJUSTED to today; a split between them flips the outcome sign silently. We fail
 * closed — flag such rows 'split_skip' (correct left NULL, excluded from win rate) rather than
 * write a corrupted label. Same-trading-day rows share a basis and skip the check.
 */
import { NextResponse } from 'next/server'
import { predictionsRepo } from '@/repositories/predictionsRepository'
import { checkSplitBasis, fetchPolygonClose, realizedDirection, ymd } from '@/lib/predictionLedger'

export const dynamic = 'force-dynamic'

async function handle() {
  const unresolved = await predictionsRepo.findUnresolvedLedger()

  let resolved = 0
  let pending = 0
  let splitSkipped = 0
  const details: Array<Record<string, unknown>> = []

  // Cache closes per (ticker, day) and split checks per (ticker, refDate->today).
  const closeCache = new Map<string, number | null>()
  const splitCache = new Map<string, Awaited<ReturnType<typeof checkSplitBasis>>>()

  // The adjusted close is fetched as-of NOW; the raw reference was captured on tradingDay.
  // The split window is therefore (tradingDay, today] — see DEFECT C fence.
  const today = ymd(new Date())

  for (const row of unresolved) {
    if (!row.tradingDay || row.referencePrice == null || !row.predictedDirection) {
      pending++
      details.push({ id: row.id, resolved: false, reason: 'missing_fields' })
      continue
    }

    const day = ymd(row.tradingDay)

    // [database 2026-06-16] DEFECT C fence: the stored reference_price is RAW (tradingDay basis)
    // but fetchPolygonClose returns the close ADJUSTED to today. If a split executed in
    // (tradingDay, today], the two are on different bases and realizedDirection would flip
    // SILENTLY. Fail closed: detect the split (or any inability to determine it) and flag the
    // row 'split_skip' (correct left NULL, excluded from win rate, never re-examined). Same-day
    // rows short-circuit to 'same_basis' with no Polygon call.
    const splitKey = `${row.ticker}:${day}`
    let basis = splitCache.get(splitKey)
    if (basis === undefined) {
      basis = await checkSplitBasis(row.ticker, day, today)
      splitCache.set(splitKey, basis)
    }
    if (basis.kind === 'split_detected' || basis.kind === 'unknown') {
      await predictionsRepo.flagSplitSkip(row.id)
      splitSkipped++
      details.push({
        id: row.id,
        ticker: row.ticker,
        day,
        resolved: false,
        reason: 'split_skip',
        basis: basis.kind,
        ...(basis.kind === 'split_detected' ? { split_execution_dates: basis.executionDates } : {}),
      })
      continue
    }

    const cacheKey = `${row.ticker}:${day}`
    let close = closeCache.get(cacheKey)
    if (close === undefined) {
      close = await fetchPolygonClose(row.ticker, day)
      closeCache.set(cacheKey, close)
    }

    if (close == null) {
      // Close not available yet (market not closed / Polygon lag) -> leave unresolved.
      pending++
      details.push({ id: row.id, ticker: row.ticker, day, resolved: false, reason: 'close_unavailable' })
      continue
    }

    const refPrice = Number(row.referencePrice)
    const actual = realizedDirection(refPrice, close)
    // FLAT (close == reference) counts as the opposite of the prediction (a non-win),
    // i.e. resolve to the direction that makes `correct=false`.
    const actualDirection: 'LONG' | 'SHORT' =
      actual === 'FLAT' ? (row.predictedDirection === 'LONG' ? 'SHORT' : 'LONG') : actual

    await predictionsRepo.resolveLedgerOutcome(row.id, {
      resolvedPrice: close,
      actualDirection,
      resolvedAt: new Date(),
    })
    resolved++
    details.push({
      id: row.id,
      ticker: row.ticker,
      day,
      resolved: true,
      predicted: row.predictedDirection,
      actual: actualDirection,
      correct: row.predictedDirection === actualDirection,
      reference_price: refPrice,
      close,
    })
  }

  return NextResponse.json({
    examined: unresolved.length,
    resolved,
    pending,
    split_skipped: splitSkipped,
    details,
  })
}

// [database 2026-06-14] Cron auth guard (see log/route.ts). Write route — only the
// scheduler may trigger it; Vercel cron auto-sends Bearer ${CRON_SECRET}.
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
