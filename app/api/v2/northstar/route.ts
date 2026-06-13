/**
 * Northstar & Swing Data API
 * GET /api/v2/northstar
 *
 * Uses local ML server (localhost:5001) with full models + swing data
 */
import { NextResponse } from 'next/server'

export const dynamic = 'force-dynamic'

const ML_SERVER_URL = process.env.ML_SERVER_URL || process.env.NEXT_PUBLIC_ML_SERVER_URL || 'https://project-genesis-6roa.onrender.com'

export async function GET(request: Request) {
  try {
    const { searchParams } = new URL(request.url)
    const ticker = searchParams.get('ticker') || 'SPY'

    const mtfUrl = new URL(`${ML_SERVER_URL}/mtf`)
    mtfUrl.searchParams.set('tickers', ticker)

    const response = await fetch(mtfUrl.toString(), { cache: 'no-store' })

    if (!response.ok) {
      const text = await response.text()
      return NextResponse.json(
        {
          error: 'ML server returned error',
          status: response.status,
          details: text,
        },
        { status: 502 }
      )
    }

    const data = await response.json()

    // [backend 2026-06-13] Stop passing swing through blind; mark it unverified.
    // Reason: this proxy feeds /ticker/[symbol]'s SwingRecommendation. It previously
    //   did `swing: td.swing` verbatim, so the rejected 2024-era swing pickles
    //   rendered as confident BUY_NOW / ~95% calls. ALL swing models sit under
    //   "rejected" in ml/v6_models/MANIFEST.json (no top-level swing entry exists),
    //   so swing is categorically unverified — verified:false is hardcoded here.
    //   Per-field nulls are now preserved (matching analysis.py's None for absent
    //   1d/3d horizons and the mtf transform at app/api/v2/analysis/mtf/route.ts:81-98),
    //   and models_loaded keys off the always-present-when-loaded 5d/10d pair.
    // Revisit: flip verified:true when a swing model earns a top-level MANIFEST entry.
    const isFiniteNumber = (v: unknown): v is number =>
      typeof v === 'number' && Number.isFinite(v)

    // Transform MTF response to consistent format
    const transformed: Record<string, any> = {
      tickers: {},
      analysis_type: data.analysis_type,
      generated_at: data.generated_at,
      session: data.session,
      pipeline_version: data.pipeline_version,
      summary: data.summary,
    }

    if (data.tickers) {
      // MTF format: { tickers: { SPY: { intraday: {...}, swing: {...} } } }
      for (const [sym, tickerData] of Object.entries(data.tickers)) {
        const td = tickerData as any

        // Swing: preserve nulls; 1d/3d are per-horizon optional on the backend,
        // so models_loaded keys off the always-present-when-loaded 5d/10d pair.
        // verified is always false — every swing model is rejected by the gate.
        const swingV6 = td.swing?.v6_swing ?? null
        const swingLoaded =
          isFiniteNumber(swingV6?.prob_5d_up) &&
          isFiniteNumber(swingV6?.prob_10d_up)
        const swing = td.swing ? {
          ...td.swing,
          v6_swing: swingV6 ? {
            ...swingV6,
            prob_1d_up: swingV6.prob_1d_up ?? null,
            prob_3d_up: swingV6.prob_3d_up ?? null,
            prob_5d_up: swingV6.prob_5d_up ?? null,
            prob_10d_up: swingV6.prob_10d_up ?? null,
            signal_1d: swingV6.signal_1d ?? null,
            signal_3d: swingV6.signal_3d ?? null,
            signal_5d: swingV6.signal_5d ?? null,
            signal_10d: swingV6.signal_10d ?? null,
          } : null,
          models_loaded: swingLoaded,
          verified: false,
        } : null

        transformed.tickers[sym] = {
          northstar: td.intraday,
          swing,
          alignment: td.alignment,
          current_price: td.current_price,
        }
      }
    }

    return NextResponse.json(transformed)
  } catch (error) {
    return NextResponse.json(
      {
        error: 'ML server unavailable',
        message: 'ML server connection failed',
        details: error instanceof Error ? error.message : 'Unknown error',
      },
      { status: 503 }
    )
  }
}
