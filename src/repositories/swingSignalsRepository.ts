/**
 * Swing Signals Repository
 * Handles all database operations for the swing_signals table.
 *
 * ISOLATED from the R13 V6 predictions ledger (predictionsRepository): a swing signal
 * fills at T+1 and is carried up to horizon_days, exiting on whichever of target/stop/time
 * fires first. Its win-rate basis (status='resolved' AND correct IS NOT NULL) is its own and
 * never mixes with the same-day prediction ledger.
 *
 * [database 2026-06-16] New isolated swing-signal repository (additive only).
 * Reason: 10-day bracket resolution needs its own table + aggregation, not the V6 ledger's.
 * Revisit: stable; revisit if multi-leg brackets or rule_version semantics change.
 */

import { prisma } from '@/lib/prisma'
import { SwingSignal } from '@prisma/client'

/** Inputs to log a pending swing signal at GENERATION time (no entry/outcome yet). */
export interface SwingSignalPendingInput {
  ticker: string
  ruleVersion: string
  signalDate: Date // prior-close date whose conditions fired (date-only, UTC midnight)
  z20: number // audit: z-score at signal
  sma200: number // audit: trend filter level at signal
  atr: number // ATR for bracket sizing
}

/** Inputs written when the T+1 fill occurs (status -> 'open'). */
export interface SwingSignalEnteredInput {
  entryDate: Date
  entryPrice: number
  atr: number
  targetPrice: number
  stopPrice: number
}

/** Inputs written when the bracket closes (status -> 'resolved'). */
export interface SwingSignalResolveInput {
  exitDate: Date
  exitPrice: number
  exitReason: 'target' | 'stop' | 'time'
  netReturn: number
  correct: boolean // net_return > 0
}

/**
 * One win-rate bucket. Mirrors LiveWinRateBucket from predictionsRepository so the read
 * route can reuse the same display contract (scope / n / correct / winRate / date range).
 */
export interface SwingWinRateBucket {
  scope: string // 'overall' | ticker
  n: number
  correct: number
  winRate: number | null
  firstSignalDate: string | null
  lastSignalDate: string | null
}

export class SwingSignalsRepository {
  /**
   * Log a swing signal at GENERATION time, idempotent on (ticker, ruleVersion, signalDate).
   * If a row already exists for that natural key it is a NO-OP — the existing row is returned
   * unchanged (we never clobber an in-flight or resolved signal at generation). Returns the row.
   */
  async upsertPending(input: SwingSignalPendingInput): Promise<SwingSignal> {
    const ticker = input.ticker.toUpperCase()

    const existing = await prisma.swingSignal.findUnique({
      where: {
        ticker_ruleVersion_signalDate: {
          ticker,
          ruleVersion: input.ruleVersion,
          signalDate: input.signalDate,
        },
      },
    })
    if (existing) return existing // idempotent no-op

    return await prisma.swingSignal.create({
      data: {
        ticker,
        ruleVersion: input.ruleVersion,
        signalDate: input.signalDate,
        z20: input.z20,
        sma200: input.sma200,
        atr: input.atr,
        status: 'pending_entry',
        source: 'live',
      },
    })
  }

  /**
   * Record the T+1 fill: write entry fields + bracket levels and move status to 'open'.
   * Only transitions a row that is still pending_entry (no-op-safe if already open/resolved).
   */
  async markEntered(id: string, input: SwingSignalEnteredInput): Promise<SwingSignal> {
    const row = await prisma.swingSignal.findUnique({ where: { id } })
    if (!row) throw new Error(`SwingSignal ${id} not found`)
    if (row.status !== 'pending_entry') return row // already entered/resolved/skipped — idempotent

    return await prisma.swingSignal.update({
      where: { id },
      data: {
        entryDate: input.entryDate,
        entryPrice: input.entryPrice,
        atr: input.atr,
        targetPrice: input.targetPrice,
        stopPrice: input.stopPrice,
        status: 'open',
      },
    })
  }

  /**
   * Mark a signal that never filled as terminal 'skipped' (no outcome is written).
   * Only transitions a row still pending_entry; idempotent otherwise.
   */
  async markSkipped(id: string, _reason?: string): Promise<SwingSignal> {
    const row = await prisma.swingSignal.findUnique({ where: { id } })
    if (!row) throw new Error(`SwingSignal ${id} not found`)
    if (row.status !== 'pending_entry') return row // already entered/resolved/skipped — idempotent

    return await prisma.swingSignal.update({
      where: { id },
      data: { status: 'skipped' },
    })
  }

  /**
   * Fetch all rows in a given lifecycle state (for the resolver/generator to find
   * pending_entry rows to fill and open rows to check against the bracket).
   */
  async getByStatus(status: string): Promise<SwingSignal[]> {
    return await prisma.swingSignal.findMany({
      where: { status },
      orderBy: { signalDate: 'asc' },
    })
  }

  /**
   * Resolve an open signal: write the bracket exit + outcome and move status to 'resolved'
   * with resolvedAt=now(). Idempotent — only resolves a row not already resolved.
   */
  async resolveSignal(id: string, input: SwingSignalResolveInput): Promise<SwingSignal> {
    const row = await prisma.swingSignal.findUnique({ where: { id } })
    if (!row) throw new Error(`SwingSignal ${id} not found`)
    if (row.status === 'resolved') return row // already resolved — idempotent

    return await prisma.swingSignal.update({
      where: { id },
      data: {
        exitDate: input.exitDate,
        exitPrice: input.exitPrice,
        exitReason: input.exitReason,
        netReturn: input.netReturn,
        correct: input.correct,
        status: 'resolved',
        resolvedAt: new Date(),
      },
    })
  }

  /**
   * Rolling LIVE swing-signal win rate from RESOLVED rows only.
   * Counts status='resolved' AND correct IS NOT NULL (skipped/pending/open are excluded).
   * Returns overall + per-ticker buckets, each with N and date range — mirroring the shape
   * of predictionsRepository.getLiveWinRate() so the read route reuses the display contract.
   * winRate is null when n=0.
   */
  async getSwingWinRate(): Promise<{
    overall: SwingWinRateBucket
    byTicker: SwingWinRateBucket[]
  }> {
    const resolved = await prisma.swingSignal.findMany({
      where: {
        status: 'resolved',
        correct: { not: null },
      },
      select: { ticker: true, correct: true, signalDate: true },
    })

    const summarize = (scope: string, rows: typeof resolved): SwingWinRateBucket => {
      const n = rows.length
      const correct = rows.filter(r => r.correct === true).length
      const days = rows
        .map(r => r.signalDate)
        .filter((d): d is Date => d != null)
        .map(d => d.toISOString().slice(0, 10))
        .sort()
      return {
        scope,
        n,
        correct,
        winRate: n > 0 ? correct / n : null,
        firstSignalDate: days[0] ?? null,
        lastSignalDate: days[days.length - 1] ?? null,
      }
    }

    const tickerMap = new Map<string, typeof resolved>()
    for (const r of resolved) {
      const k = r.ticker
      if (k == null) continue
      if (!tickerMap.has(k)) tickerMap.set(k, [])
      tickerMap.get(k)!.push(r)
    }

    return {
      overall: summarize('overall', resolved),
      byTicker: Array.from(tickerMap.entries()).map(([t, rows]) => summarize(t, rows)),
    }
  }
}

export const swingSignalsRepo = new SwingSignalsRepository()
