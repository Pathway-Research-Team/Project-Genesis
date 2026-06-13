/**
 * Trading Directions API
 * GET /api/v2/trading-directions
 *
 * Proxies the Flask /trading_directions endpoint and reshapes its per-ticker
 * payload into the contract the dashboard consumes.
 */
import { NextResponse } from 'next/server'

export const dynamic = 'force-dynamic'

const ML_SERVER_URL =
  process.env.ML_SERVER_URL ||
  process.env.NEXT_PUBLIC_ML_SERVER_URL ||
  'https://project-genesis-6roa.onrender.com'

export async function GET() {
  try {
    const response = await fetch(`${ML_SERVER_URL}/trading_directions`, {
      cache: 'no-store',
    })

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

    // [backend 2026-06-13] Bridge the Flask /trading_directions field names to the dashboard contract.
    // Reason: signals.py:114-129 emits target_a_prob/target_b_prob/probability/active_target/
    //   session/price_11am/today_open/bucket/action/multipliers per ticker, but the dashboard reads
    //   probability_a/probability_b — names the API never sends — and fell back to a fabricated 0.5
    //   coin-flip because this proxy was a raw pass-through. Mirror the MTF transform seam
    //   (app/api/v2/analysis/mtf/route.ts): map target_a_prob->probability_a, target_b_prob->probability_b
    //   (real number or null), surface models_loaded so a missing model is distinguishable from a real
    //   neutral, and preserve every other field verbatim. Synthesize nothing signals.py does not emit
    //   (no current_price/position_pct/stop_loss/take_profit/confidence/model_accuracy/today_change_pct).
    // Revisit: stable unless signals.py changes its per-ticker shape.

    // Market-closed branch: pass through verbatim. Top-level carries action/reason and each
    // ticker is already {action:'NO_TRADE', reason:'Market closed'} (signals.py:44-50).
    if (!data.market_open) {
      return NextResponse.json(data)
    }

    const transformed: Record<string, any> = {
      generated_at: data.generated_at ?? null,
      market_open: data.market_open,
      current_hour: data.current_hour ?? null,
      session: data.session ?? null,
      tickers: {} as Record<string, any>,
    }

    if (data.tickers) {
      for (const [ticker, tickerData] of Object.entries(data.tickers)) {
        const td = tickerData as any

        transformed.tickers[ticker] = {
          // Map the Flask names to the dashboard contract; real number or null only.
          probability_a: typeof td.target_a_prob === 'number' ? td.target_a_prob : null,
          probability_b: typeof td.target_b_prob === 'number' ? td.target_b_prob : null,
          // Preserve every field signals.py actually emits, verbatim (null when absent).
          probability: td.probability ?? null,
          active_target: td.active_target ?? null,
          session: td.session ?? null,
          price_11am: td.price_11am ?? null,
          today_open: td.today_open ?? null,
          bucket: td.bucket ?? null,
          action: td.action ?? 'NO_TRADE',
          reason: td.reason ?? null,
          multipliers: td.multipliers ?? null,
          // True only when a real Target A probability is present (model loaded + predicted).
          models_loaded: typeof td.target_a_prob === 'number',
          // Preserve a per-ticker error if the backend ever attaches one.
          error: td.error,
        }
      }
    }

    return NextResponse.json(transformed)
  } catch (error) {
    return NextResponse.json(
      {
        error: 'ML server unavailable',
        message: 'Start ML server with: cd ml && python -m server.app',
        details: error instanceof Error ? error.message : 'Unknown error',
      },
      { status: 503 }
    )
  }
}
