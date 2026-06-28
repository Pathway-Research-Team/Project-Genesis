/**
 * Dip-in-Uptrend swing tracker — GENERATE route (isolated live tracker)
 * GET|POST /api/v2/swing/generate   (cron-triggered, ~after the open prints)
 *
 * For each of SPY/QQQ/IWM:
 *   1. Fetch ~260 daily bars through YESTERDAY (T = last completed bar).
 *   2. Compute the dip-in-uptrend indicators at T (Close>SMA200 AND z20<-2).
 *   3. If the signal fires -> upsertPending (idempotent on ticker+ruleVersion+signalDate).
 *   4. Fetch TODAY's open; if available -> markEntered (entry=open, target/stop from ATR14_T),
 *      moving the row to 'open'. If today's open is not printed yet, leave it 'pending_entry' —
 *      the next run fills it. Outcomes are NEVER written here.
 *
 * ISOLATED from the V6 predictions ledger: this route only touches swing_signals. Idempotent
 * end-to-end — re-running the same day inserts nothing new and re-entering an already-open row
 * is a no-op (markEntered guards on status).
 *
 * [backend 2026-06-16] Swing generation-time logger + T+1 fill (isolated live tracker).
 * Reason: forward-track the validated dip setup so it accrues an HONEST live win rate.
 * Revisit: stable unless the signal rule or Polygon endpoints change.
 */
import { NextResponse } from 'next/server'
import { swingSignalsRepo } from '@/repositories/swingSignalsRepository'
import {
  computeIndicatorsAtLastBar,
  signalFires,
  RULE_VERSION,
  TP_ATR,
  SL_ATR,
} from '@/lib/swingSignal'
import {
  SWING_TICKERS,
  fetchDailyBars,
  fetchOpen,
  dateOnlyUTC,
  todayET,
  etDateDaysBack,
} from '@/lib/swingLedger'

export const dynamic = 'force-dynamic'

async function handle() {
  const today = todayET()
  // ~365 calendar days back generously covers >260 trading bars (need 200 for SMA200 + buffer).
  const from = etDateDaysBack(400)

  let generated = 0
  let entered = 0
  let skipped = 0
  const details: Array<Record<string, unknown>> = []

  for (const ticker of SWING_TICKERS) {
    // Fetch through TODAY; T is the last bar STRICTLY BEFORE today (the prior completed day).
    const bars = await fetchDailyBars(ticker, from, today)
    if (bars.length === 0) {
      skipped++
      details.push({ ticker, fired: false, reason: 'no_data' })
      continue
    }

    // Drop today's (incomplete) bar if Polygon already returned it, so T = prior completed bar.
    const barsThroughT = bars[bars.length - 1].date >= today ? bars.slice(0, -1) : bars
    if (barsThroughT.length === 0) {
      skipped++
      details.push({ ticker, fired: false, reason: 'no_completed_bar' })
      continue
    }

    const T = barsThroughT[barsThroughT.length - 1].date // signalDate (prior completed day)
    const ind = computeIndicatorsAtLastBar(barsThroughT)

    if (!signalFires(ind) || !ind || ind.atr14 == null || ind.z20 == null || ind.sma200 == null) {
      skipped++
      details.push({
        ticker,
        signalDate: T,
        fired: false,
        reason: 'no_signal',
        z20: ind?.z20 ?? null,
        close: ind?.close ?? null,
        sma200: ind?.sma200 ?? null,
      })
      continue
    }

    // Signal fired -> log pending (idempotent on ticker+ruleVersion+signalDate).
    const pending = await swingSignalsRepo.upsertPending({
      ticker,
      ruleVersion: RULE_VERSION,
      signalDate: dateOnlyUTC(T),
      z20: ind.z20,
      sma200: ind.sma200,
      atr: ind.atr14,
    })
    generated++

    // Attempt the T+1 fill at TODAY's open. If it isn't printed yet, leave pending_entry.
    let filled = false
    if (pending.status === 'pending_entry') {
      const open = await fetchOpen(ticker, today)
      if (open != null) {
        const target = open + TP_ATR * ind.atr14
        const stop = open - SL_ATR * ind.atr14
        await swingSignalsRepo.markEntered(pending.id, {
          entryDate: dateOnlyUTC(today),
          entryPrice: open,
          atr: ind.atr14,
          targetPrice: target,
          stopPrice: stop,
        })
        entered++
        filled = true
        details.push({
          ticker,
          signalDate: T,
          fired: true,
          entered: true,
          entryDate: today,
          entryPrice: open,
          target,
          stop,
          z20: ind.z20,
          atr14: ind.atr14,
        })
      }
    }

    if (!filled) {
      details.push({
        ticker,
        signalDate: T,
        fired: true,
        entered: false,
        reason: pending.status === 'pending_entry' ? 'open_not_available' : `already_${pending.status}`,
        z20: ind.z20,
        atr14: ind.atr14,
      })
    }
  }

  return NextResponse.json({ generated, entered, skipped, trading_day: today, details })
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
