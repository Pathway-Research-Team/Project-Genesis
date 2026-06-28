/**
 * Predictions Repository
 * Handles all database operations for predictions table
 */

import { prisma } from '@/lib/prisma'
import { Prediction, Prisma } from '@prisma/client'

export interface PredictionFilter {
  ticker?: string
  timeframe?: string
  modelName?: string
  startDate?: Date
  endDate?: Date
}

export interface PredictionAccuracy {
  modelName: string
  totalPredictions: number
  correctPredictions: number
  accuracy: number
  avgConfidence: number
}

// --- LIVE LEDGER types (council fix R13) ------------------------------------

/** A live extreme-bucket signal as logged at GENERATION time (no outcome yet). */
export interface LedgerSignalInput {
  ticker: string
  timeframe: string // 'intraday'
  session: string // 'early' | 'late'
  tradingDay: Date // ET trading date (date-only, UTC midnight)
  predictedDirection: 'LONG' | 'SHORT'
  probability: number // 0-1
  bucket: string
  referencePrice: number // today_open (early) | price_11am (late)
  modelName: string
  modelSha256: string | null
  generatedAt: Date
  capturedHour: number // ET poll hour (DEFECT B decision-bar alignment)
  decisionHour: number // canonical decision hour for this session (early=10, late=14)
}

/** The realized outcome backfilled after close — never written with generation. */
export interface LedgerOutcomeInput {
  resolvedPrice: number
  actualDirection: 'LONG' | 'SHORT'
  resolvedAt: Date
}

export interface LiveWinRateBucket {
  scope: string // 'overall' | ticker | session
  n: number
  correct: number
  winRate: number | null
  firstTradingDay: string | null
  lastTradingDay: string | null
}

export class PredictionsRepository {
  /**
   * Create a new prediction
   */
  async create(data: Omit<Prediction, 'id' | 'createdAt'>) {
    return await prisma.prediction.create({
      data,
    })
  }

  /**
   * Insert or update prediction (upsert)
   */
  async upsert(data: Omit<Prediction, 'id' | 'createdAt'>) {
    return await prisma.prediction.upsert({
      where: {
        ticker_timeframe_timestamp_modelName: {
          ticker: data.ticker,
          timeframe: data.timeframe,
          timestamp: data.timestamp,
          modelName: data.modelName,
        },
      },
      update: {
        predictedDirection: data.predictedDirection,
        predictedChange: data.predictedChange,
        confidence: data.confidence,
        actualDirection: data.actualDirection,
        actualChange: data.actualChange,
        accuracy: data.accuracy,
      },
      create: data,
    })
  }

  /**
   * Bulk insert predictions
   */
  async createMany(data: Omit<Prediction, 'id' | 'createdAt'>[]) {
    return await prisma.prediction.createMany({
      data,
      skipDuplicates: true,
    })
  }

  /**
   * Find predictions with filters
   */
  async findMany(filter: PredictionFilter = {}, limit: number = 100) {
    const where: Prisma.PredictionWhereInput = {}

    if (filter.ticker) {
      where.ticker = filter.ticker.toUpperCase()
    }

    if (filter.timeframe) {
      where.timeframe = filter.timeframe
    }

    if (filter.modelName) {
      where.modelName = filter.modelName
    }

    if (filter.startDate || filter.endDate) {
      where.timestamp = {}
      if (filter.startDate) {
        where.timestamp.gte = filter.startDate
      }
      if (filter.endDate) {
        where.timestamp.lte = filter.endDate
      }
    }

    return await prisma.prediction.findMany({
      where,
      orderBy: { timestamp: 'desc' },
      take: limit,
    })
  }

  /**
   * Get latest prediction for a ticker/model
   */
  async getLatest(ticker: string, timeframe: string, modelName: string) {
    return await prisma.prediction.findFirst({
      where: {
        ticker: ticker.toUpperCase(),
        timeframe,
        modelName,
      },
      orderBy: { timestamp: 'desc' },
    })
  }

  /**
   * Update prediction with actual values (for backtesting)
   */
  async updateActuals(
    id: string,
    actualDirection: string,
    actualChange: number
  ) {
    const prediction = await prisma.prediction.findUnique({
      where: { id },
    })

    if (!prediction) {
      throw new Error('Prediction not found')
    }

    // Calculate accuracy (1.0 if direction matches, 0.0 if not)
    const accuracy =
      prediction.predictedDirection === actualDirection ? 1.0 : 0.0

    return await prisma.prediction.update({
      where: { id },
      data: {
        actualDirection,
        actualChange,
        accuracy,
      },
    })
  }

  /**
   * Get model accuracy statistics
   */
  async getModelAccuracy(
    modelName: string,
    ticker?: string,
    timeframe?: string,
    startDate?: Date,
    endDate?: Date
  ): Promise<PredictionAccuracy | null> {
    const where: Prisma.PredictionWhereInput = {
      modelName,
      actualDirection: { not: null }, // Only include predictions with actuals
    }

    if (ticker) {
      where.ticker = ticker.toUpperCase()
    }

    if (timeframe) {
      where.timeframe = timeframe
    }

    if (startDate || endDate) {
      where.timestamp = {}
      if (startDate) {
        where.timestamp.gte = startDate
      }
      if (endDate) {
        where.timestamp.lte = endDate
      }
    }

    const result = await prisma.prediction.aggregate({
      where,
      _count: { id: true },
      _avg: {
        accuracy: true,
        confidence: true,
      },
    })

    if (result._count.id === 0) {
      return null
    }

    const correctPredictions = await prisma.prediction.count({
      where: {
        ...where,
        accuracy: 1.0,
      },
    })

    return {
      modelName,
      totalPredictions: result._count.id,
      correctPredictions,
      accuracy: Number(result._avg.accuracy) || 0,
      avgConfidence: Number(result._avg.confidence) || 0,
    }
  }

  /**
   * Get all model accuracies
   */
  async getAllModelAccuracies(
    ticker?: string,
    timeframe?: string
  ): Promise<PredictionAccuracy[]> {
    // Get unique model names
    const models = await prisma.prediction.groupBy({
      by: ['modelName'],
      where: {
        ticker: ticker ? ticker.toUpperCase() : undefined,
        timeframe,
        actualDirection: { not: null },
      },
    })

    const accuracies = await Promise.all(
      models.map(m =>
        this.getModelAccuracy(m.modelName, ticker, timeframe)
      )
    )

    return accuracies.filter((a): a is PredictionAccuracy => a !== null)
  }

  /**
   * Get prediction time series (for charting)
   */
  async getPredictionTimeSeries(
    ticker: string,
    timeframe: string,
    modelName: string,
    startDate?: Date,
    endDate?: Date,
    limit: number = 1000
  ) {
    const where: Prisma.PredictionWhereInput = {
      ticker: ticker.toUpperCase(),
      timeframe,
      modelName,
    }

    if (startDate || endDate) {
      where.timestamp = {}
      if (startDate) {
        where.timestamp.gte = startDate
      }
      if (endDate) {
        where.timestamp.lte = endDate
      }
    }

    const data = await prisma.prediction.findMany({
      where,
      orderBy: { timestamp: 'asc' },
      take: limit,
      select: {
        timestamp: true,
        predictedDirection: true,
        predictedChange: true,
        confidence: true,
        actualDirection: true,
        actualChange: true,
        accuracy: true,
      },
    })

    return data.map(point => ({
      time: point.timestamp.getTime(),
      predictedDirection: point.predictedDirection,
      predictedChange: point.predictedChange ? Number(point.predictedChange) : null,
      confidence: point.confidence ? Number(point.confidence) : null,
      actualDirection: point.actualDirection,
      actualChange: point.actualChange ? Number(point.actualChange) : null,
      accuracy: point.accuracy ? Number(point.accuracy) : null,
    }))
  }

  /**
   * Get count of predictions
   */
  async count(filter: PredictionFilter = {}): Promise<number> {
    const where: Prisma.PredictionWhereInput = {}

    if (filter.ticker) {
      where.ticker = filter.ticker.toUpperCase()
    }

    if (filter.timeframe) {
      where.timeframe = filter.timeframe
    }

    if (filter.modelName) {
      where.modelName = filter.modelName
    }

    if (filter.startDate || filter.endDate) {
      where.timestamp = {}
      if (filter.startDate) {
        where.timestamp.gte = filter.startDate
      }
      if (filter.endDate) {
        where.timestamp.lte = filter.endDate
      }
    }

    return await prisma.prediction.count({ where })
  }

  /**
   * Delete old predictions (for cleanup)
   */
  async deleteOlderThan(date: Date) {
    return await prisma.prediction.deleteMany({
      where: {
        timestamp: {
          lt: date,
        },
      },
    })
  }

  // ===========================================================================
  // LIVE PREDICTION LEDGER (council fix R13)
  // [database 2026-06-14] Generation-time logging + close-time backfill of
  //   extreme-bucket signals. Generation NEVER writes an outcome; resolve NEVER
  //   touches the prediction fields. Idempotent per (ticker, session, trading_day).
  // ===========================================================================

  /**
   * Log a live extreme-bucket signal at GENERATION time, keyed by (ticker, session, trading_day)
   * via the partial unique index `predictions_ledger_uq` (WHERE source='live'), which Prisma's
   * typed upsert cannot target.
   *
   * [database 2026-06-16] DEFECT B fence: the hourly log cron may fire several times per session.
   * Previously ON CONFLICT DO NOTHING froze the FIRST extreme poll, which is NOT the canonical
   * decision bar the MANIFEST scores (early 10:00 / late 14:00 ET). We now ON CONFLICT DO UPDATE
   * to keep the poll CLOSEST to the decision hour:
   *   - replace the stored row only if |captured_hour - decision_hour| of the incoming poll is
   *     STRICTLY less than the stored row's distance (ties keep the incumbent -> repeated same-hour
   *     polls are no-ops), AND
   *   - never overwrite a row that has already been resolved/flagged (resolved_at IS NULL AND
   *     resolution_status IS NULL) — generation must never clobber an outcome (leakage discipline).
   * This converges each (ticker, session, day) onto the decision-bar probability/reference as the
   * session progresses, making live apples-to-apples with the backtest.
   *
   * @returns 1 if the row was inserted or moved closer to the decision bar; 0 if it was a no-op.
   */
  async logLedgerSignal(input: LedgerSignalInput): Promise<number> {
    // `timestamp` (legacy NOT NULL column) = generation instant for ledger rows.
    const affected = await prisma.$executeRaw`
      INSERT INTO predictions (
        id, ticker, timeframe, "timestamp", model_name,
        predicted_direction, confidence,
        source, session, trading_day, probability, bucket,
        reference_price, model_sha256, generated_at, captured_hour, created_at
      ) VALUES (
        uuid_generate_v4(), ${input.ticker.toUpperCase()}, ${input.timeframe}, ${input.generatedAt}, ${input.modelName},
        ${input.predictedDirection}, ${input.probability},
        'live', ${input.session}, ${input.tradingDay}::date, ${input.probability}, ${input.bucket},
        ${input.referencePrice}, ${input.modelSha256}, ${input.generatedAt}, ${input.capturedHour}, NOW()
      )
      ON CONFLICT (ticker, session, trading_day) WHERE source = 'live'
      DO UPDATE SET
        predicted_direction = EXCLUDED.predicted_direction,
        confidence          = EXCLUDED.confidence,
        probability         = EXCLUDED.probability,
        bucket              = EXCLUDED.bucket,
        reference_price     = EXCLUDED.reference_price,
        model_sha256        = EXCLUDED.model_sha256,
        generated_at        = EXCLUDED.generated_at,
        captured_hour       = EXCLUDED.captured_hour,
        "timestamp"         = EXCLUDED."timestamp"
      WHERE predictions.resolved_at IS NULL
        AND predictions.resolution_status IS NULL
        AND (
          predictions.captured_hour IS NULL
          OR abs(EXCLUDED.captured_hour - ${input.decisionHour}) < abs(predictions.captured_hour - ${input.decisionHour})
        )
    `
    // $executeRaw returns rows affected: 1 for a fresh insert OR a qualifying decision-bar update,
    // 0 when the WHERE blocked the update (incumbent already at/closer to the decision bar, or resolved).
    return affected
  }

  /**
   * Find live ledger rows that have NOT yet been resolved (no outcome backfilled).
   * Optionally bounded to a trading day; otherwise returns all unresolved (today + any prior).
   *
   * [database 2026-06-16] Also exclude rows with a terminal resolution_status (DEFECT C):
   *   a 'split_skip' row has resolvedAt NULL (we never wrote an outcome) but must NOT be
   *   re-examined every backfill — the split-basis mismatch is permanent. Filtering on
   *   resolutionStatus: null keeps the backfill from spinning on poisoned rows.
   */
  async findUnresolvedLedger(tradingDay?: Date) {
    return await prisma.prediction.findMany({
      where: {
        source: 'live',
        resolvedAt: null,
        resolutionStatus: null,
        ...(tradingDay ? { tradingDay } : {}),
      },
      orderBy: { tradingDay: 'asc' },
    })
  }

  /**
   * Backfill the realized outcome for a single ledger row. BACKFILL-ONLY: writes
   * actualDirection / correct / accuracy / resolvedPrice / resolvedAt and nothing else.
   * No-op-safe: only updates rows still unresolved (resolvedAt IS NULL).
   */
  async resolveLedgerOutcome(id: string, outcome: LedgerOutcomeInput) {
    const row = await prisma.prediction.findUnique({ where: { id } })
    if (!row) throw new Error(`Ledger prediction ${id} not found`)
    if (row.resolvedAt) return row // already resolved — idempotent

    const correct = row.predictedDirection === outcome.actualDirection
    return await prisma.prediction.update({
      where: { id },
      data: {
        actualDirection: outcome.actualDirection,
        resolvedPrice: outcome.resolvedPrice,
        correct,
        accuracy: correct ? 1.0 : 0.0,
        resolvedAt: outcome.resolvedAt,
        resolutionStatus: 'resolved',
      },
    })
  }

  /**
   * DEFECT C fail-closed flag (R13.1): a corporate split fell between the RAW reference
   * date and the ADJUSTED close date, so the two prices are on different adjustment bases
   * and any computed direction would be silently corrupted. We mark the row terminal WITHOUT
   * writing an outcome: resolutionStatus='split_skip', correct/actualDirection left NULL, so
   * the row is excluded from getLiveWinRate and never re-examined by the backfill. Idempotent.
   */
  async flagSplitSkip(id: string): Promise<Prediction> {
    const row = await prisma.prediction.findUnique({ where: { id } })
    if (!row) throw new Error(`Ledger prediction ${id} not found`)
    if (row.resolutionStatus) return row // already terminal — idempotent
    return await prisma.prediction.update({
      where: { id },
      data: { resolutionStatus: 'split_skip' },
    })
  }

  /**
   * Rolling LIVE extreme-bucket win rate from RESOLVED ledger rows only.
   * Returns overall + per-ticker + per-session buckets, each with N and date range.
   * This is the LIVE number shown next to the backtest manifest number.
   */
  async getLiveWinRate(): Promise<{
    overall: LiveWinRateBucket
    byTicker: LiveWinRateBucket[]
    bySession: LiveWinRateBucket[]
  }> {
    // Win rate is computed ONLY from cleanly-resolved rows. `correct IS NOT NULL` already
    // excludes DEFECT C split_skip rows (we never write `correct` for them). We also OR-guard
    // resolutionStatus explicitly: 'resolved' (post-migration-004 clean rows) OR NULL (rows
    // resolved before 004, which keep counting). A bare `not: 'split_skip'` would WRONGLY drop
    // NULL rows under Prisma's three-valued NULL semantics, so we spell the OR out.
    const resolved = await prisma.prediction.findMany({
      where: {
        source: 'live',
        resolvedAt: { not: null },
        correct: { not: null },
        OR: [{ resolutionStatus: 'resolved' }, { resolutionStatus: null }],
      },
      select: { ticker: true, session: true, correct: true, tradingDay: true },
    })

    const summarize = (scope: string, rows: typeof resolved): LiveWinRateBucket => {
      const n = rows.length
      const correct = rows.filter(r => r.correct === true).length
      const days = rows
        .map(r => r.tradingDay)
        .filter((d): d is Date => d != null)
        .map(d => d.toISOString().slice(0, 10))
        .sort()
      return {
        scope,
        n,
        correct,
        winRate: n > 0 ? correct / n : null,
        firstTradingDay: days[0] ?? null,
        lastTradingDay: days[days.length - 1] ?? null,
      }
    }

    const groupBy = <K extends string>(key: (r: (typeof resolved)[number]) => K | null) => {
      const map = new Map<K, typeof resolved>()
      for (const r of resolved) {
        const k = key(r)
        if (k == null) continue
        if (!map.has(k)) map.set(k, [])
        map.get(k)!.push(r)
      }
      return map
    }

    const tickerMap = groupBy(r => (r.ticker as string) ?? null)
    const sessionMap = groupBy(r => (r.session as string) ?? null)

    return {
      overall: summarize('overall', resolved),
      byTicker: Array.from(tickerMap.entries()).map(([t, rows]) => summarize(t, rows)),
      bySession: Array.from(sessionMap.entries()).map(([s, rows]) => summarize(s, rows)),
    }
  }
}

export const predictionsRepo = new PredictionsRepository()
