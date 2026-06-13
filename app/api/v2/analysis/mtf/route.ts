/**
 * Multi-Timeframe Analysis API
 * GET /api/v2/analysis/mtf?tickers=SPY,QQQ,IWM
 *
 * Combines INTRADAY (V6 + Northstar) and SWING (V6 SWING + RPE SWING)
 * for comprehensive market view across timeframes.
 */
import { NextResponse } from 'next/server'

export const dynamic = 'force-dynamic'

const ML_SERVER_URL =
  process.env.ML_SERVER_URL ||
  process.env.NEXT_PUBLIC_ML_SERVER_URL ||
  'https://project-genesis-6roa.onrender.com'

export async function GET(request: Request) {
  try {
    const { searchParams } = new URL(request.url)
    const tickers = searchParams.get('tickers')

    const url = new URL(`${ML_SERVER_URL}/mtf`)
    if (tickers) url.searchParams.set('tickers', tickers)

    const response = await fetch(url.toString(), {
      cache: 'no-store',
    })

    if (!response.ok) {
      const text = await response.text()
      return NextResponse.json(
        { error: 'ML server returned error', status: response.status, details: text },
        { status: 502 }
      )
    }

    const data = await response.json()

    // [backend 2026-06-12] Stop fabricating data for missing models.
    // Reason: defaulting absent probabilities to 0.5, absent signals to NEUTRAL, and
    //   absent price to 0 made a missing model indistinguishable
    //   from a real neutral prediction, and td.alignment is an OBJECT
    //   ({status, direction|intraday/swing, confidence, recommendation?} built at
    //   ml/server/routes/analysis.py:457-478) — the old string compare against
    //   'bullish'/'bearish' never matched, rebranding backend CONFLICT as PARTIAL/MEDIUM.
    //   Nulls are now preserved verbatim and per-timeframe models_loaded flags say
    //   whether real model numbers are present.
    // Revisit: R9 adds manifest-sourced model accuracy alongside these flags.

    const isFiniteNumber = (v: unknown): v is number =>
      typeof v === 'number' && Number.isFinite(v)

    // Transform ML server response to match frontend expectations
    const transformed: Record<string, any> = {
      ...data,
      tickers: {}
    }

    if (data.tickers) {
      for (const [ticker, tickerData] of Object.entries(data.tickers)) {
        const td = tickerData as any

        // Intraday: preserve nulls; models_loaded only when real numbers exist
        const intradayV6 = td.intraday?.v6 ?? null
        const intradayLoaded =
          isFiniteNumber(intradayV6?.target_a_prob) &&
          isFiniteNumber(intradayV6?.target_b_prob)
        const intraday = td.intraday ? {
          v6: intradayV6 ? {
            target_a_prob: intradayV6.target_a_prob ?? null,
            target_b_prob: intradayV6.target_b_prob ?? null,
            session: intradayV6.session ?? null,
            signal: intradayV6.signal ?? null
          } : null,
          phase4: td.intraday.phase4 ?? null,
          models_loaded: intradayLoaded
        } : null

        // Swing: preserve nulls; 1d/3d are per-horizon optional on the backend,
        // so models_loaded keys off the always-present-when-loaded 5d/10d pair
        const swingV6 = td.swing?.v6_swing ?? null
        const swingLoaded =
          isFiniteNumber(swingV6?.prob_5d_up) &&
          isFiniteNumber(swingV6?.prob_10d_up)
        const swing = td.swing ? {
          v6_swing: swingV6 ? {
            prob_1d_up: swingV6.prob_1d_up ?? null,
            prob_3d_up: swingV6.prob_3d_up ?? null,
            prob_5d_up: swingV6.prob_5d_up ?? null,
            prob_10d_up: swingV6.prob_10d_up ?? null,
            signal_1d: swingV6.signal_1d ?? null,
            signal_3d: swingV6.signal_3d ?? null,
            signal_5d: swingV6.signal_5d ?? null,
            signal_10d: swingV6.signal_10d ?? null
          } : null,
          phase4: td.swing.phase4 ?? null,
          models_loaded: swingLoaded
        } : null

        transformed.tickers[ticker] = {
          current_price: td.current_price ?? null,
          intraday,
          swing,
          // Backend alignment object passes through verbatim (ALIGNED/PARTIAL/CONFLICT)
          alignment: td.alignment ?? null,
          error: td.error
        }
      }
    }

    return NextResponse.json(transformed)
  } catch (error) {
    return NextResponse.json(
      {
        error: 'ML server unavailable',
        details: error instanceof Error ? error.message : 'Unknown error',
      },
      { status: 503 }
    )
  }
}
