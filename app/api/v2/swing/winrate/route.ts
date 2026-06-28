/**
 * Dip-in-Uptrend swing tracker — WIN RATE route (isolated live tracker)
 * GET /api/v2/swing/winrate
 *
 * The LIVE swing win rate from RESOLVED swing_signals only (status='resolved' AND correct NOT
 * NULL): overall + per-ticker, each with N and the signal-date range. This is a SEPARATE
 * provenance from both the V6 live ledger and the V6 backtest manifest — labeled distinctly.
 *
 * Honesty gating (prosecutor's statistical-power floor): below SWING_MIN_N (40) resolved signals
 * we refuse to show a percentage and report "building track record (N)"; at/above the floor we
 * report "X% live (correct/n)". winRate is null when n=0. We NEVER coalesce to a fabricated rate.
 *
 * [backend 2026-06-16] Swing live win-rate reader with 40-sample honesty floor (isolated).
 * Reason: publish the swing tracker's HONEST live win rate, distinct from V6 numbers.
 * Revisit: stable unless getSwingWinRate() shape or the floor change.
 */
import { NextResponse } from 'next/server'
import { swingSignalsRepo } from '@/repositories/swingSignalsRepository'
import { SWING_MIN_N } from '@/lib/swingLedger'

export const dynamic = 'force-dynamic'

/** The single honest overall label for the swing tracker. */
function swingLabel(n: number): string {
  if (n === 0) return 'no live swing signals yet'
  if (n < SWING_MIN_N) return `building track record (${n} signal${n === 1 ? '' : 's'})`
  return `live, ${n} signals`
}

export async function GET() {
  try {
    const result = await swingSignalsRepo.getSwingWinRate()
    const n = result.overall.n
    return NextResponse.json({
      source: 'live_swing',
      ruleVersion: 'dip_uptrend_v1',
      minN: SWING_MIN_N,
      building: n < SWING_MIN_N,
      label: swingLabel(n),
      ...result,
    })
  } catch (e) {
    return NextResponse.json(
      { source: 'live_swing', error: e instanceof Error ? e.message : 'unknown' },
      { status: 500 }
    )
  }
}
