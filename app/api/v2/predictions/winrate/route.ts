/**
 * Live Prediction Ledger — WIN RATE route (council fix R13)
 * GET /api/v2/predictions/winrate
 *
 * The LIVE extreme-bucket win rate, computed ONLY from RESOLVED ledger rows:
 * overall + per-ticker + per-session, each with N (sample count) and the trading-day
 * range. This is the honest "live, N signals" number the dashboard shows next to the
 * backtest manifest accuracy. When N=0 the win rate is null and the label must read
 * "backtest, not live" — there is no live evidence yet.
 *
 * [database 2026-06-14] Live ledger win-rate reader (R13).
 * Reason: publish the rolling LIVE win rate the charter makes us own.
 * Revisit: stable.
 */
import { NextResponse } from 'next/server'
import { predictionsRepo } from '@/repositories/predictionsRepository'

export const dynamic = 'force-dynamic'

export async function GET() {
  try {
    const result = await predictionsRepo.getLiveWinRate()
    return NextResponse.json({
      source: 'live',
      label: result.overall.n > 0 ? `live, ${result.overall.n} signals` : 'backtest, not live',
      ...result,
    })
  } catch (e) {
    return NextResponse.json(
      { source: 'live', error: e instanceof Error ? e.message : 'unknown' },
      { status: 500 }
    )
  }
}
