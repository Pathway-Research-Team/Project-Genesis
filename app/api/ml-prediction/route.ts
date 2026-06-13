import { NextRequest, NextResponse } from 'next/server'
import { spawn } from 'child_process'
import path from 'path'
import fs from 'fs'

// [backend 2026-06-13] Added an `available` flag and deleted every fabricated path (council fix A3).
//   The old route shipped np.random.seed(42) mock features + a generateFallbackPrediction with
//   hardcoded 0.5/0.3/0.15/0.2 touch probabilities, confidence 0.5, vwap 475, rsi_14 55 — all
//   served to the ticker page as authoritative "% prob" / "Signal Confidence" under an "(ML)" badge.
//   Now: a real model output sets available:true; otherwise we return {available:false} (no levels,
//   no probabilities) and the ticker page renders "unavailable" instead of a confident-looking guess.
//   Trained models are gitignored and python3/pandas/joblib are absent on Vercel serverless, so the
//   honest answer in production is almost always available:false — never a fabricated 50%.
// Reason: a missing model must never masquerade as a real prediction (display-fidelity charter).
// Revisit: separate backlog re-routes this through the /api/v2 Flask models; until then, gate honestly.

interface MLPrediction {
  available: true
  date: string
  symbol: string
  vwap: number
  unit: number
  levels: {
    long: { t1: number; t2: number; t3: number; stop_loss: number }
    short: { t1: number; t2: number; t3: number; stop_loss: number }
  }
  probabilities: {
    long: { touch_t1: number; touch_t2: number; touch_t3: number; touch_sl: number }
    short: { touch_t1: number; touch_t2: number; touch_t3: number; touch_sl: number }
  }
  first_touch_probs: Record<string, number>
  recommendation: {
    bias: 'LONG' | 'SHORT' | 'NEUTRAL'
    confidence: number
    rationale: string
  }
}

interface MLUnavailable {
  available: false
  symbol: string
  reason: string
}

type MLResponse = MLPrediction | MLUnavailable

// Cache successful predictions for 5 minutes
let cachedPrediction: MLPrediction | null = null
let cacheTime: number = 0
const CACHE_TTL = 5 * 60 * 1000 // 5 minutes

export async function GET(request: NextRequest) {
  const { searchParams } = new URL(request.url)
  const symbol = searchParams.get('symbol') || 'SPY'
  const currentPrice = parseFloat(searchParams.get('price') || '0')

  // Serve a cached real prediction if fresh
  if (cachedPrediction && Date.now() - cacheTime < CACHE_TTL) {
    if (currentPrice > 0) {
      return NextResponse.json(updateLevelsWithPrice(cachedPrediction, currentPrice))
    }
    return NextResponse.json(cachedPrediction)
  }

  const mlPipelinePath = path.join(process.cwd(), 'ml_pipeline')

  // No trained models present (the *.joblib pickles are gitignored; ml_pipeline/models is absent
  // on Vercel serverless) -> unavailable, never a default. Check before spawning python at all.
  const modelsDir = path.join(mlPipelinePath, 'models')
  if (!fs.existsSync(modelsDir)) {
    return unavailable(symbol, 'No trained models available on this deployment')
  }

  try {
    const prediction = await runPythonInference(mlPipelinePath, symbol, currentPrice)

    // Cache the real result
    cachedPrediction = prediction
    cacheTime = Date.now()

    return NextResponse.json(prediction)
  } catch (error) {
    // python3 spawn failed (no python3/pandas/joblib on Vercel serverless), the inference raised,
    // or it timed out. Signal unavailable — NEVER a hardcoded fallback prediction.
    console.error('[ML-Prediction] Unavailable:', error)
    return unavailable(symbol, error instanceof Error ? error.message : 'ML inference unavailable')
  }
}

function unavailable(symbol: string, reason: string): NextResponse {
  const body: MLUnavailable = { available: false, symbol, reason }
  return NextResponse.json(body)
}

function runPythonInference(mlPath: string, symbol: string, price: number): Promise<MLPrediction> {
  return new Promise((resolve, reject) => {
    // No mock features and no hardcoded rsi/vwap: if real features/labels are absent the script
    // raises so the route returns available:false rather than predicting on fabricated inputs.
    const pythonScript = `
import sys
sys.path.insert(0, '${mlPath}')
import json
import os
import pandas as pd
from datetime import datetime

os.chdir('${mlPath}')

try:
    from inference import PlanGenerator
    import numpy as np

    features_path = 'data/features.parquet'
    labels_path = 'data/labels.parquet'
    if not os.path.exists(features_path) or not os.path.exists(labels_path):
        raise FileNotFoundError('Real feature/label data not available; refusing to predict on mock inputs')

    features_df = pd.read_parquet(features_path)
    latest_features = features_df.iloc[-1].to_dict()

    labels_df = pd.read_parquet(labels_path)
    latest_labels = labels_df.iloc[-1]
    vwap = float(latest_labels.get('vwap'))
    unit = float(latest_labels.get('unit'))

    generator = PlanGenerator(model_dir='models')
    plan = generator.generate_plan(
        features=latest_features,
        vwap=vwap,
        unit=unit,
        date=datetime.now().strftime('%Y-%m-%d'),
        symbol='${symbol}'
    )

    print(plan.to_json())
except Exception as e:
    import traceback
    error_result = {
        "error": str(e),
        "traceback": traceback.format_exc()
    }
    print(json.dumps(error_result))
`

    const python = spawn('python3', ['-c', pythonScript], {
      env: { ...process.env },
      cwd: mlPath,
    })

    let stdout = ''
    let stderr = ''

    python.stdout.on('data', (data) => {
      stdout += data.toString()
    })

    python.stderr.on('data', (data) => {
      stderr += data.toString()
    })

    python.on('close', (code) => {
      if (code !== 0) {
        reject(new Error(`Python exited with code ${code}: ${stderr}`))
        return
      }

      try {
        const result = JSON.parse(stdout.trim())
        if (result.error) {
          reject(new Error(result.error))
          return
        }
        resolve({ available: true, ...(result as Omit<MLPrediction, 'available'>) })
      } catch (e) {
        reject(new Error('Failed to parse ML output'))
      }
    })

    python.on('error', (err) => {
      reject(err)
    })

    // Timeout after 10 seconds
    setTimeout(() => {
      python.kill()
      reject(new Error('ML inference timeout'))
    }, 10000)
  })
}

function updateLevelsWithPrice(prediction: MLPrediction, currentPrice: number): MLPrediction {
  // Recalculate levels using current price as VWAP
  const unit = currentPrice * 0.007 // ~0.7% of price as unit

  return {
    ...prediction,
    vwap: currentPrice,
    unit,
    levels: {
      long: {
        t1: currentPrice + 0.5 * unit,
        t2: currentPrice + 1.0 * unit,
        t3: currentPrice + 1.5 * unit,
        stop_loss: currentPrice - 1.25 * unit,
      },
      short: {
        t1: currentPrice - 0.5 * unit,
        t2: currentPrice - 1.0 * unit,
        t3: currentPrice - 1.5 * unit,
        stop_loss: currentPrice + 1.25 * unit,
      },
    },
  }
}
