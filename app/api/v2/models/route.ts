/**
 * Models Status API
 * GET /api/v2/models
 *
 * Proxies the Flask /models endpoint, which reports per-ticker loaded flags and
 * GATE-VERIFIED extreme-bucket accuracy sourced from ml/v6_models/MANIFEST.json
 * (verified:true/source:'manifest' for intraday; verified:false/accuracy:null for
 * swing — every swing pickle was rejected by the promotion gate). The frontend
 * consumes this instead of hardcoded accuracy literals.
 *
 * // [ml-engineer 2026-06-13] New proxy for gate-verified /models accuracy (council fix D3).
 * // Reason: frontend needs the manifest extreme-bucket numbers, not self-reported acc_*.
 * // Revisit: stable unless the /models response shape changes in ml/server/routes/health.py.
 */
import { NextResponse } from 'next/server'

export const dynamic = 'force-dynamic'

const ML_SERVER_URL =
  process.env.ML_SERVER_URL ||
  process.env.NEXT_PUBLIC_ML_SERVER_URL ||
  'https://project-genesis-6roa.onrender.com'

export async function GET() {
  try {
    const response = await fetch(`${ML_SERVER_URL}/models`, {
      cache: 'no-store',
    })

    if (!response.ok) {
      const text = await response.text()
      return NextResponse.json(
        { error: 'ML server returned error', status: response.status, details: text },
        { status: 502 }
      )
    }

    // Already frontend-shaped by the Flask /models handler — pass through.
    const data = await response.json()
    return NextResponse.json(data)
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
