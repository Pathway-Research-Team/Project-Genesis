'use client'

import { useState, useEffect } from 'react'

// [backend 2026-06-13] Removed every fabrication (probabilities defaulted to a coin-flip, price to
//   zero, and a hardcoded win-rate table labeled "Win Rate" whose numbers were not the verified
//   ones) — council fix D2.
// Reason: a missing model rendered an identical confident card; the displayed accuracy was
//   invented, not the gate-verified extreme-bucket number now sourced from /api/v2/models.
// Revisit: stable unless the trading-directions / models proxy shapes change.
interface IntradayData {
  action: string
  target_a_prob: number | null  // Close > Open
  target_b_prob: number | null  // Close > 11 AM
  session: 'early' | 'late' | null
  models_loaded: boolean
  price_11am: number | null
  reason: string | null
}

// Gate-verified extreme-bucket accuracy from /api/v2/models (null when proxy down / unverified).
interface AccuracyData {
  early: number | null
  late: number | null
  verified: boolean
  eval_window?: string | null
}

interface IntradayRecommendationProps {
  symbol: string
}

const isFiniteNum = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v)

export function IntradayRecommendation({ symbol }: IntradayRecommendationProps) {
  const [data, setData] = useState<IntradayData | null>(null)
  const [accuracy, setAccuracy] = useState<AccuracyData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [marketClosed, setMarketClosed] = useState(false)

  useEffect(() => {
    const fetchData = async () => {
      try {
        setLoading(true)
        const response = await fetch(`/api/v2/trading-directions`)
        if (!response.ok) throw new Error('Failed to fetch')

        const result = await response.json()

        // Check if market is closed
        if (result.market_open === false) {
          setMarketClosed(true)
          setData(null)
          setError(null)
          return
        }

        setMarketClosed(false)
        const tickerData = result.tickers?.[symbol]

        if (tickerData) {
          // Coalesce to null, NEVER 0.5 / 0 — a missing model must not look like a real 50%.
          setData({
            action: tickerData.action || 'NO_TRADE',
            target_a_prob: isFiniteNum(tickerData.probability_a) ? tickerData.probability_a : null,
            target_b_prob: isFiniteNum(tickerData.probability_b) ? tickerData.probability_b : null,
            session: tickerData.session ?? null,
            models_loaded: tickerData.models_loaded === true,
            price_11am: isFiniteNum(tickerData.price_11am) ? tickerData.price_11am : null,
            reason: tickerData.reason ?? null
          })
          setError(null)
        } else {
          setError('No data available')
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Unknown error')
      } finally {
        setLoading(false)
      }
    }

    fetchData()
    const interval = setInterval(fetchData, 60000)
    return () => clearInterval(interval)
  }, [symbol])

  // Fetch gate-verified accuracy; null on any failure -> "accuracy unavailable", never a literal.
  useEffect(() => {
    const fetchAccuracy = async () => {
      try {
        const response = await fetch('/api/v2/models')
        if (!response.ok) {
          setAccuracy(null)
          return
        }
        const result = await response.json()
        const v6 = result.models?.[symbol]?.v6_accuracy
        if (v6 && v6.verified === true) {
          setAccuracy({
            early: isFiniteNum(v6.early) ? v6.early : null,
            late: isFiniteNum(v6.late) ? v6.late : null,
            verified: true,
            eval_window: v6.eval_window ?? null
          })
        } else {
          setAccuracy(null)
        }
      } catch {
        setAccuracy(null)
      }
    }

    fetchAccuracy()
    const interval = setInterval(fetchAccuracy, 60000)
    return () => clearInterval(interval)
  }, [symbol])

  if (loading) {
    return (
      <div className="rounded-xl border border-gray-700 bg-gray-900/50 p-4">
        <div className="flex items-center gap-2 text-gray-400">
          <div className="animate-spin h-4 w-4 border-2 border-cyan-400 border-t-transparent rounded-full" />
          <span className="text-sm">Loading {symbol}...</span>
        </div>
      </div>
    )
  }

  // Market closed state
  if (marketClosed) {
    return (
      <div className="rounded-xl border border-gray-700 bg-gray-900/50 p-4">
        <div className="flex items-center justify-between mb-2">
          <span className="font-bold text-white">{symbol}</span>
          <span className="text-xs px-2 py-1 rounded bg-gray-700 text-gray-400">
            MARKET CLOSED
          </span>
        </div>
        <div className="text-gray-500 text-sm">
          Signals available during market hours (9:30 AM - 4:00 PM ET)
        </div>
        <div className="mt-3 pt-3 border-t border-gray-700">
          <div className="text-xs text-gray-600">
            V6 Intraday predictions update every minute during trading
          </div>
        </div>
      </div>
    )
  }

  // Derive the active probability from the real keys (late -> Target B, else Target A).
  // null when the model is down or the number is absent — handled by the unavailable branch.
  const activeProb: number | null = data
    ? (data.session === 'late' ? data.target_b_prob : data.target_a_prob)
    : null

  // Unavailable when fetch errored, no ticker data, the model isn't loaded, or the active
  // probability is not a finite number — a missing model must never paint a confident 50%.
  if (error || !data || !data.models_loaded || !isFiniteNum(activeProb)) {
    const modelDown = !data || !data.models_loaded
    return (
      <div className="rounded-xl border border-gray-700 bg-gray-900/50 p-4">
        <div className="flex items-center gap-2 text-gray-400">
          <span className="text-yellow-500">⚠</span>
          <span className="text-sm">{modelDown ? 'Model unavailable' : 'Data unavailable'}</span>
        </div>
        <div className="text-xs text-gray-600 mt-1">
          {modelDown
            ? 'No prediction — V6 intraday model not loaded on the ML server'
            : 'No finite probability for this session'}
        </div>
      </div>
    )
  }

  const targetLabel = data.session === 'late' ? 'Close > 11AM' : 'Close > Open'

  let recommendation: {
    action: string
    color: string
    bgColor: string
    borderColor: string
    description: string
  }

  if (activeProb >= 0.85) {
    recommendation = {
      action: 'STRONG BUY',
      color: 'text-green-400',
      bgColor: 'bg-green-900/30',
      borderColor: 'border-green-500/50',
      description: 'High conviction bullish signal'
    }
  } else if (activeProb >= 0.75) {
    recommendation = {
      action: 'BUY CALL',
      color: 'text-green-400',
      bgColor: 'bg-green-900/20',
      borderColor: 'border-green-500/40',
      description: 'Bullish signal - expect higher close'
    }
  } else if (activeProb <= 0.15) {
    recommendation = {
      action: 'STRONG SELL',
      color: 'text-red-400',
      bgColor: 'bg-red-900/30',
      borderColor: 'border-red-500/50',
      description: 'High conviction bearish signal'
    }
  } else if (activeProb <= 0.25) {
    recommendation = {
      action: 'BUY PUT',
      color: 'text-red-400',
      bgColor: 'bg-red-900/20',
      borderColor: 'border-red-500/40',
      description: 'Bearish signal - expect lower close'
    }
  } else {
    recommendation = {
      action: 'NO TRADE',
      color: 'text-yellow-400',
      bgColor: 'bg-yellow-900/10',
      borderColor: 'border-yellow-500/30',
      description: 'Neutral zone - wait for clearer signal'
    }
  }

  // Gate-verified extreme-bucket accuracy for the active session from /api/v2/models.
  // null => "accuracy unavailable" — NEVER a hardcoded literal.
  const verifiedAccuracy: number | null = accuracy
    ? (data.session === 'late' ? accuracy.late : accuracy.early)
    : null

  return (
    <div className={`rounded-xl border p-4 transition-all ${recommendation.bgColor} ${recommendation.borderColor}`}>
      {/* Header */}
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <span className={`px-3 py-1.5 rounded-lg font-bold text-sm ${
            recommendation.action.includes('BUY') && !recommendation.action.includes('PUT')
              ? 'bg-green-500 text-white'
              : recommendation.action.includes('PUT') || recommendation.action.includes('SELL')
              ? 'bg-red-500 text-white'
              : 'bg-yellow-500 text-black'
          }`}>
            {recommendation.action}
          </span>
          {(activeProb >= 0.85 || activeProb <= 0.15) && (
            <span className="text-xs px-2 py-0.5 rounded bg-white/10 text-white font-medium">
              HIGH CONVICTION
            </span>
          )}
        </div>
        {/* Price not carried by trading-directions — the dashboard owns the live price feed. */}
      </div>

      {/* Probability Display */}
      <div className="flex items-center gap-4 mb-3">
        <div className="flex-1">
          <div className={`text-3xl font-bold ${recommendation.color}`}>
            {Math.round(activeProb * 100)}%
          </div>
          <div className="text-gray-500 text-xs">{targetLabel}</div>
        </div>
        <div className="text-right">
          <div className="text-gray-400 text-sm">Verified Accuracy</div>
          {isFiniteNum(verifiedAccuracy) ? (
            <>
              <div className="text-cyan-400 font-bold">
                {Math.round(verifiedAccuracy * 100)}%
                <span className="ml-1 text-[10px] text-emerald-500 font-normal">verified</span>
              </div>
              {accuracy?.eval_window && (
                <div className="text-[10px] text-gray-600 font-mono">eval {accuracy.eval_window}</div>
              )}
            </>
          ) : (
            <div className="text-gray-500 text-xs">accuracy unavailable</div>
          )}
        </div>
      </div>

      {/* Session Info */}
      <div className="bg-gray-800/50 rounded-lg p-2 mb-3">
        <div className="flex justify-between text-xs">
          <span className="text-gray-500">Session</span>
          <span className={data.session === 'late' ? 'text-emerald-400' : 'text-amber-400'}>
            {data.session === 'late' ? '⏰ Late (Peak Accuracy)' : '🌅 Early Session'}
          </span>
        </div>
        {data.session === 'late' && data.price_11am && (
          <div className="flex justify-between text-xs mt-1">
            <span className="text-gray-500">11 AM Price</span>
            <span className="text-gray-300">${data.price_11am.toFixed(2)}</span>
          </div>
        )}
      </div>

      {/* Reasoning */}
      <div className="text-xs text-gray-400">
        <span className={recommendation.color}>{recommendation.description}</span>
        {data.reason && (
          <span className="block mt-1 text-gray-500">{data.reason}</span>
        )}
      </div>

      {/* Both Probabilities — real number or a dash; null is never coerced to a percentage. */}
      <div className="grid grid-cols-2 gap-2 mt-3 pt-3 border-t border-gray-700">
        <div className="text-center">
          <div className="text-gray-500 text-xs">Target A</div>
          {isFiniteNum(data.target_a_prob) ? (
            <div className={`font-bold ${
              data.target_a_prob >= 0.75 ? 'text-green-400' :
              data.target_a_prob <= 0.25 ? 'text-red-400' : 'text-yellow-400'
            }`}>
              {Math.round(data.target_a_prob * 100)}%
            </div>
          ) : (
            <div className="font-bold text-gray-600">—</div>
          )}
          <div className="text-gray-600 text-xs">Close {'>'} Open</div>
        </div>
        <div className="text-center">
          <div className="text-gray-500 text-xs">Target B</div>
          {isFiniteNum(data.target_b_prob) ? (
            <div className={`font-bold ${
              data.target_b_prob >= 0.75 ? 'text-green-400' :
              data.target_b_prob <= 0.25 ? 'text-red-400' : 'text-yellow-400'
            }`}>
              {Math.round(data.target_b_prob * 100)}%
            </div>
          ) : (
            <div className="font-bold text-gray-600">—</div>
          )}
          <div className="text-gray-600 text-xs">Close {'>'} 11AM</div>
        </div>
      </div>
    </div>
  )
}
