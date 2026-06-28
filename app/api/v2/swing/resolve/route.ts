/**
 * Dip-in-Uptrend swing tracker — RESOLVE route (isolated live tracker)
 * GET|POST /api/v2/swing/resolve   (cron-triggered, after close)
 *
 * Two jobs, both idempotent:
 *   A. Back-fill any 'pending_entry' row whose entry day now has a printed open (a generate run
 *      that ran before the open prints leaves these; we fill them here -> 'open').
 *   B. For every 'open' row, fetch daily bars from entryDate forward and replay the touch bracket:
 *        - target/stop TOUCHED -> resolve immediately (the touch is authoritative the day it occurs).
 *        - no touch AND >= horizonDays bars have elapsed (the 10th bar is closed) -> TIME exit at the
 *          close of the 10th bar.
 *        - otherwise (fewer than horizon bars, no touch yet) -> leave 'open', resolve a later run.
 *      net_return = gross - LIVE_COST (5bp); correct = net_return > 0.
 *
 * Outcomes live ONLY here (never co-written with generation -> no leakage). ISOLATED from the V6
 * ledger: touches only swing_signals.
 *
 * [backend 2026-06-16] Swing bracket resolver + pending-entry backfill (isolated live tracker).
 * Reason: a swing signal is only proof once its 10-day bracket is replayed against realized bars.
 * Revisit: stable unless the bracket rule, horizon, or live cost change.
 */
import { NextResponse } from 'next/server'
import { swingSignalsRepo } from '@/repositories/swingSignalsRepository'
import { replayBracket, TP_ATR, SL_ATR } from '@/lib/swingSignal'
import type { DailyBar } from '@/lib/swingSignal'
import {
  fetchDailyBars,
  fetchOpen,
  ymd,
  dateOnlyUTC,
  todayET,
  LIVE_COST,
} from '@/lib/swingLedger'

export const dynamic = 'force-dynamic'

/** YYYY-MM-DD of a Prisma @db.Date value (stored at UTC midnight). */
function dateStr(d: Date): string {
  return ymd(new Date(d))
}

async function handle() {
  const today = todayET()

  let examined = 0
  let resolved = 0
  let entered = 0
  let stillOpen = 0
  const details: Array<Record<string, unknown>> = []

  // --- A. Back-fill pending_entry rows whose entry day (the signal's T+1) now has an open. ---
  const pending = await swingSignalsRepo.getByStatus('pending_entry')
  for (const row of pending) {
    examined++
    if (row.atr == null) {
      stillOpen++
      details.push({ id: row.id, ticker: row.ticker, phase: 'pending_entry', reason: 'missing_atr' })
      continue
    }
    // The T+1 fill date is the first trading day AFTER signalDate. We fetch a short window after
    // the signal and take the first bar strictly after it as the entry day; its open is the fill.
    const sig = dateStr(row.signalDate)
    const bars = await fetchDailyBars(row.ticker, sig, today)
    const after = bars.filter(b => b.date > sig)
    if (after.length === 0) {
      stillOpen++
      details.push({ id: row.id, ticker: row.ticker, phase: 'pending_entry', reason: 'no_entry_bar_yet' })
      continue
    }
    const entryDate = after[0].date
    const open = await fetchOpen(row.ticker, entryDate)
    if (open == null) {
      stillOpen++
      details.push({ id: row.id, ticker: row.ticker, phase: 'pending_entry', reason: 'open_unavailable' })
      continue
    }
    const atr = Number(row.atr)
    await swingSignalsRepo.markEntered(row.id, {
      entryDate: dateOnlyUTC(entryDate),
      entryPrice: open,
      atr,
      targetPrice: open + TP_ATR * atr,
      stopPrice: open - SL_ATR * atr,
    })
    entered++
    details.push({ id: row.id, ticker: row.ticker, phase: 'pending_entry', entered: true, entryDate, entryPrice: open })
  }

  // --- B. Resolve open rows whose bracket has reached a terminal exit. ---
  const open = await swingSignalsRepo.getByStatus('open')
  for (const row of open) {
    examined++
    if (row.entryDate == null || row.entryPrice == null || row.atr == null) {
      stillOpen++
      details.push({ id: row.id, ticker: row.ticker, phase: 'open', reason: 'missing_entry_fields' })
      continue
    }

    const entryDate = dateStr(row.entryDate)
    const entryPrice = Number(row.entryPrice)
    const atr = Number(row.atr)
    const horizon = row.horizonDays ?? 10

    // Bars from the entry bar (inclusive) forward, capped at the horizon window.
    const allBars = await fetchDailyBars(row.ticker, entryDate, today)
    const fromEntry: DailyBar[] = allBars.filter(b => b.date >= entryDate)
    if (fromEntry.length === 0) {
      stillOpen++
      details.push({ id: row.id, ticker: row.ticker, phase: 'open', reason: 'no_bars_from_entry' })
      continue
    }

    const result = replayBracket(entryPrice, atr, fromEntry, horizon)
    if (!result) {
      stillOpen++
      details.push({ id: row.id, ticker: row.ticker, phase: 'open', reason: 'replay_no_bars' })
      continue
    }

    // Terminality: target/stop touches are authoritative immediately. A 'time' result is only
    // authoritative once the FULL horizon has elapsed (>= horizon bars present from entry);
    // with fewer bars present replayBracket reports 'time' on the last available bar prematurely.
    const isTerminal =
      result.exitReason !== 'time' || fromEntry.length >= horizon

    if (!isTerminal) {
      stillOpen++
      details.push({
        id: row.id,
        ticker: row.ticker,
        phase: 'open',
        reason: 'window_incomplete',
        bars_elapsed: fromEntry.length,
        horizon,
      })
      continue
    }

    const netReturn = result.grossReturn - LIVE_COST
    const correct = netReturn > 0
    await swingSignalsRepo.resolveSignal(row.id, {
      exitDate: dateOnlyUTC(result.exitDate),
      exitPrice: result.exitPrice,
      exitReason: result.exitReason,
      netReturn,
      correct,
    })
    resolved++
    details.push({
      id: row.id,
      ticker: row.ticker,
      phase: 'open',
      resolved: true,
      exitReason: result.exitReason,
      exitDate: result.exitDate,
      exitPrice: result.exitPrice,
      grossReturn: result.grossReturn,
      netReturn,
      correct,
    })
  }

  return NextResponse.json({ examined, resolved, entered, stillOpen, trading_day: today, details })
}

// [backend 2026-06-16] Cron auth guard (mirrors predictions/log + backfill). Write route —
// only the scheduler may trigger it; Vercel cron auto-sends `Authorization: Bearer ${CRON_SECRET}`.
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
