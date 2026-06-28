'use client'

import { useRouter } from 'next/navigation'
import { useState, useEffect, useMemo } from 'react'
import { useMultiTickerData } from '@/hooks/useMultiTickerData'
import { NorthstarPanel } from '@/components/NorthstarPanel'
import { ModelCarousel } from '@/components/ModelCarousel'
import { polygonWebSocketService, Trade } from '@/services/polygonWebSocket'
import { fetchLiveWinRate, liveWinRateLabel, type WinRateResponse } from '@/lib/liveWinRate'
import {
  fetchSwingWinRate,
  swingWinRateLabel,
  type SwingWinRateResponse,
} from '@/lib/swingWinRate'

// [backend 2026-06-15] Surface the R13 live prediction ledger (overall win rate) honestly.
// Reason: GET /api/v2/predictions/winrate was live but consumed by zero UI; show the LIVE
//   number (or the honest "building"/"backtest, not live" empty state while n<10) next to the
//   backtest MANIFEST accuracy, and relabel that manifest number "backtest" so the two
//   provenances (ledger live vs manifest backtest) are never conflated.
// Revisit: stable unless /api/v2/predictions/winrate response shape changes.

// [backend 2026-06-14] de-noise: removed dead northstar fetch loop + swing/intraday state,
//   the unmodeled-ticker card, the duplicate intraday recommendations panel, and two unused
//   action-label helpers; standardized late/early session labels.
// Reason: each rendered a confusing or fabricated half-card or burned a 60s poll feeding nothing.
// Revisit: stable.

// [backend 2026-06-13] Aligned to the real /api/v2/trading-directions contract (council fix D2).
// Reason: this interface declared keys (probability_a/probability_b non-null, model_accuracy,
//   current_price, position_pct, stop_loss, take_profit, confidence, today_change_pct) the proxy
//   never sends — so every read silently fell back to a fabricated 0.5 coin-flip / $0 / 0%.
//   The proxy emits probability_a/probability_b/probability as a real number OR null, an
//   active_target string, and a models_loaded boolean that distinguishes "model down" from
//   a genuine neutral. Price now comes only from the live websocket / polygon feed, never the
//   trading-directions payload, and verified accuracy comes from /api/v2/models.
// Revisit: stable unless the proxy transform in app/api/v2/trading-directions/route.ts changes.
interface TickerDirection {
  action: 'LONG' | 'SHORT' | 'NO_TRADE'
  reason: string | null
  probability_a: number | null
  probability_b: number | null
  probability: number | null
  active_target: 'A' | 'B' | null
  bucket: string | null
  today_open: number | null
  price_11am: number | null
  session: 'early' | 'late' | null
  multipliers: Record<string, number> | null
  models_loaded: boolean
  error?: string
}

// Per-ticker gate-verified accuracy from /api/v2/models. v6_accuracy is present only when
// v6_loaded is true; it is verified:true with manifest numbers, or verified:false otherwise.
interface ModelAccuracy {
  early: number | null
  late: number | null
  verified: boolean
  source?: string
  eval_window?: string | null
  sha256?: string | null
}
interface ModelStatus {
  v6_loaded: boolean
  v6_accuracy?: ModelAccuracy
}
interface ModelsResponse {
  active_version?: string
  models?: Record<string, ModelStatus>
}

// Top-level shape from app/api/v2/trading-directions/route.ts. The proxy no longer
// synthesizes the best-ticker / summary / ET-clock fields (Flask never produced them).
interface TradingData {
  generated_at: string | null
  current_hour: number | null
  session: 'early' | 'late' | null
  market_open: boolean
  tickers: Record<string, TickerDirection>
  action?: string
  reason?: string
}

const SYMBOLS = ['SPY', 'QQQ', 'IWM']

// Track locked signals to prevent flip-flopping
interface LockedSignal {
  direction: 'BULLISH' | 'BEARISH'
  confidence: number
  lockedAt: string // hour when locked, e.g. "12:00"
}
type LockedSignals = Record<string, LockedSignal>

// Countdown component for Target B (activates at 12 PM ET - late session)
function TargetBCountdown() {
  const [timeLeft, setTimeLeft] = useState('')

  useEffect(() => {
    const updateCountdown = () => {
      const now = new Date()
      const etTime = new Date(now.toLocaleString('en-US', { timeZone: 'America/New_York' }))
      const hours = etTime.getHours()
      const minutes = etTime.getMinutes()
      const seconds = etTime.getSeconds()

      // Target B activates at 12:00 PM ET (late session starts)
      if (hours >= 12) {
        setTimeLeft('Active')
        return
      }

      // Calculate time until 12 PM
      const targetHour = 12
      const hoursLeft = targetHour - hours - 1
      const minutesLeft = 59 - minutes
      const secondsLeft = 60 - seconds

      if (hoursLeft > 0) {
        setTimeLeft(`${hoursLeft}h ${minutesLeft}m`)
      } else {
        setTimeLeft(`${minutesLeft}m ${secondsLeft}s`)
      }
    }

    updateCountdown()
    const interval = setInterval(updateCountdown, 1000)
    return () => clearInterval(interval)
  }, [])

  return (
    <div className="flex justify-between items-center">
      <span className="text-gray-500 text-xs">Target B <span className="text-gray-600">(12 PM ET)</span></span>
      <span className="text-yellow-400 text-sm font-mono">{timeLeft}</span>
    </div>
  )
}

// Live price data from WebSocket
interface LivePriceData {
  price: number
  lastUpdate: number
  flash: 'up' | 'down' | null
}

export default function Dashboard() {
  const router = useRouter()
  const [currentTime, setCurrentTime] = useState(new Date())
  const [marketStatus, setMarketStatus] = useState<'Pre-Market' | 'Open' | 'Closed' | 'After-Hours'>('Open')
  const [tradingData, setTradingData] = useState<TradingData | null>(null)
  const [loading, setLoading] = useState(true)
  const [lockedSignals, setLockedSignals] = useState<LockedSignals>({})
  const [livePrices, setLivePrices] = useState<Map<string, LivePriceData>>(new Map())
  const [wsConnected, setWsConnected] = useState(false)
  // Gate-verified extreme-bucket accuracy per ticker from /api/v2/models (null when proxy down).
  const [modelsData, setModelsData] = useState<ModelsResponse | null>(null)
  // Live prediction-ledger win rate from /api/v2/predictions/winrate (null when fetch fails).
  // Distinct provenance from modelsData: this is the LIVE (source:'live') number, not backtest.
  const [winRate, setWinRate] = useState<WinRateResponse | null>(null)
  // Live SWING tracker win rate from /api/v2/swing/winrate (null when fetch fails). A THIRD,
  // ISOLATED provenance — the dip-in-uptrend 10-day bracket — never mixed with V6 live/backtest.
  const [swingWinRate, setSwingWinRate] = useState<SwingWinRateResponse | null>(null)

  // Get current hour in ET for signal locking
  const getCurrentHourET = () => {
    const now = new Date()
    const etTime = new Date(now.toLocaleString('en-US', { timeZone: 'America/New_York' }))
    return `${etTime.getHours()}:00`
  }

  // Lock a signal for a ticker
  const lockSignal = (symbol: string, direction: 'BULLISH' | 'BEARISH', confidence: number) => {
    const hourKey = `${symbol}_${getCurrentHourET()}`
    if (!lockedSignals[hourKey]) {
      setLockedSignals(prev => ({
        ...prev,
        [hourKey]: { direction, confidence, lockedAt: getCurrentHourET() }
      }))
    }
  }

  // Check if signal has flipped from locked
  const hasSignalFlipped = (symbol: string, currentDirection: 'BULLISH' | 'BEARISH'): LockedSignal | null => {
    const hourKey = `${symbol}_${getCurrentHourET()}`
    const locked = lockedSignals[hourKey]
    if (locked && locked.direction !== currentDirection) {
      return locked
    }
    return null
  }

  // Fetch real ticker data from Polygon.io
  const { tickers: polygonTickers, isLoading, error } = useMultiTickerData(SYMBOLS, true, 30000)

  // Fetch V6 trading directions
  useEffect(() => {
    const fetchDirections = async () => {
      try {
        const response = await fetch('/api/v2/trading-directions')
        if (response.ok) {
          const data = await response.json()
          setTradingData(data)
        }
      } catch (err) {
        console.error('Failed to fetch trading directions:', err)
      } finally {
        setLoading(false)
      }
    }

    fetchDirections()
    const interval = setInterval(fetchDirections, 60000)
    return () => clearInterval(interval)
  }, [])

  // Fetch gate-verified model accuracy (council fix D2/D3). On any non-ok / network
  // failure we leave modelsData null and the UI renders "accuracy unavailable" — never a literal.
  useEffect(() => {
    const fetchModels = async () => {
      try {
        const response = await fetch('/api/v2/models')
        if (response.ok) {
          const data: ModelsResponse = await response.json()
          setModelsData(data)
        } else {
          setModelsData(null)
        }
      } catch (err) {
        console.error('Failed to fetch model accuracy:', err)
        setModelsData(null)
      }
    }

    fetchModels()
    const interval = setInterval(fetchModels, 60000)
    return () => clearInterval(interval)
  }, [])

  // Fetch the LIVE prediction-ledger win rate (council fix R13). Graceful: fetchLiveWinRate
  // returns null on any non-ok / network failure, and we render nothing extra in that case —
  // never a fabricated rate. While n=0 the payload itself carries the honest empty state.
  useEffect(() => {
    const loadWinRate = async () => {
      setWinRate(await fetchLiveWinRate())
    }

    loadWinRate()
    const interval = setInterval(loadWinRate, 60000)
    return () => clearInterval(interval)
  }, [])

  // Fetch the LIVE swing tracker win rate (isolated dip-in-uptrend tracker). Graceful: returns
  // null on any failure and we render the muted "building" empty state — never a fabricated rate.
  useEffect(() => {
    const loadSwing = async () => {
      setSwingWinRate(await fetchSwingWinRate())
    }
    loadSwing()
    const interval = setInterval(loadSwing, 60000)
    return () => clearInterval(interval)
  }, [])

  // Update clock
  useEffect(() => {
    const interval = setInterval(() => setCurrentTime(new Date()), 1000)
    return () => clearInterval(interval)
  }, [])

  // Determine market status
  useEffect(() => {
    const updateMarketStatus = () => {
      const now = new Date()
      const etTime = new Date(now.toLocaleString('en-US', { timeZone: 'America/New_York' }))
      const hours = etTime.getHours()
      const minutes = etTime.getMinutes()
      const day = etTime.getDay()

      if (day === 0 || day === 6) {
        setMarketStatus('Closed')
        return
      }

      if (hours < 9 || (hours === 9 && minutes < 30)) {
        setMarketStatus('Pre-Market')
      } else if (hours < 16) {
        setMarketStatus('Open')
      } else if (hours < 20) {
        setMarketStatus('After-Hours')
      } else {
        setMarketStatus('Closed')
      }
    }

    updateMarketStatus()
    const interval = setInterval(updateMarketStatus, 60000)
    return () => clearInterval(interval)
  }, [])

  // WebSocket subscription for instant price updates
  useEffect(() => {
    // Connect to WebSocket
    polygonWebSocketService.connect()
      .then(() => setWsConnected(true))
      .catch(() => setWsConnected(false))

    // Subscribe to all symbols
    const unsubscribes = SYMBOLS.map(symbol => {
      return polygonWebSocketService.onTrade(symbol, (trade: Trade) => {
        setLivePrices(prev => {
          const newMap = new Map(prev)
          const current = prev.get(symbol)
          const flash: 'up' | 'down' | null = current
            ? (trade.price > current.price ? 'up' : trade.price < current.price ? 'down' : null)
            : null

          newMap.set(symbol, {
            price: trade.price,
            lastUpdate: Date.now(),
            flash
          })

          // Clear flash after animation
          if (flash) {
            setTimeout(() => {
              setLivePrices(p => {
                const updated = new Map(p)
                const data = updated.get(symbol)
                if (data) {
                  updated.set(symbol, { ...data, flash: null })
                }
                return updated
              })
            }, 300)
          }

          return newMap
        })
      })
    })

    return () => {
      unsubscribes.forEach(unsub => unsub())
    }
  }, [])

  // Combine polygon data with ML signals and live WebSocket prices.
  // [backend 2026-06-13] No fabrication: probabilities are the real number or null,
  // price comes only from the websocket/polygon feed (never the ML payload), and no ticker
  // is dropped for a missing price — a price-unavailable card renders instead. Verified
  // accuracy is sourced from /api/v2/models per active session.
  const isFiniteNum = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v)

  const tickers = useMemo(() => {
    return SYMBOLS.map(symbol => {
      const polygonData = polygonTickers.get(symbol)
      const mlData = tradingData?.tickers?.[symbol]
      const liveData = livePrices.get(symbol)
      const modelStatus = modelsData?.models?.[symbol]

      // Price comes ONLY from the live feed: websocket if recent, else polygon REST. Never
      // from the ML payload (it doesn't carry one). null => render a price-unavailable state.
      const useWebSocketPrice = liveData && (Date.now() - liveData.lastUpdate < 60000)
      const price: number | null = useWebSocketPrice
        ? liveData.price
        : (isFiniteNum(polygonData?.price) ? polygonData!.price : null)

      const action = mlData?.action ?? 'NO_TRADE'
      const session = mlData?.session ?? null
      const modelsLoaded = mlData?.models_loaded === true

      // Active target chosen by the API (B only when 11AM price present); displayed
      // probability is driven off that target. Real number or null — never 0.5.
      const activeTarget = mlData?.active_target ?? null
      const probabilityA = isFiniteNum(mlData?.probability_a) ? mlData!.probability_a : null
      const probabilityB = isFiniteNum(mlData?.probability_b) ? mlData!.probability_b : null
      const apiProbability = isFiniteNum(mlData?.probability) ? mlData!.probability : null
      const activeProbability =
        apiProbability ?? (activeTarget === 'B' ? probabilityB : probabilityA)

      // Verified extreme-bucket accuracy for the active session. null unless /api/v2/models
      // returned verified:true AND the model is loaded AND the session's number exists.
      const v6Accuracy = modelStatus?.v6_loaded ? modelStatus.v6_accuracy : undefined
      const accVerified = v6Accuracy?.verified === true
      const accValue = accVerified
        ? (session === 'late' ? v6Accuracy?.late : v6Accuracy?.early)
        : null
      const accuracy = isFiniteNum(accValue) ? accValue : null
      const accuracyEvalWindow = accVerified ? (v6Accuracy?.eval_window ?? null) : null

      return {
        symbol,
        price,                                   // number | null
        priceFlash: liveData?.flash ?? null,
        lastUpdate: liveData?.lastUpdate ?? null,
        // Change% comes only from the polygon feed; null => render a dash, never green 0.00%.
        changePercent: isFiniteNum(polygonData?.changePercent) ? polygonData!.changePercent : null,
        action,
        modelsLoaded,
        probabilityA,                            // number | null
        probabilityB,                            // number | null
        activeTarget,                            // 'A' | 'B' | null
        activeProbability,                       // number | null
        bucket: mlData?.bucket ?? null,
        reason: mlData?.reason ?? '',
        session,                                 // 'early' | 'late' | null
        todayOpen: isFiniteNum(mlData?.today_open) ? mlData!.today_open : null,
        price11am: isFiniteNum(mlData?.price_11am) ? mlData!.price_11am : null,
        accuracy,                                // number | null (verified only)
        accuracyEvalWindow,                      // string | null
      }
    })
  }, [polygonTickers, tradingData, livePrices, modelsData])

  const getActionStyle = (action: string) => {
    switch (action) {
      case 'LONG': return 'bg-green-900/40 border-green-500/50'
      case 'SHORT': return 'bg-red-900/40 border-red-500/50'
      default: return 'bg-gray-900/40 border-gray-700'
    }
  }

  const getActionBadge = (action: string) => {
    switch (action) {
      case 'LONG': return 'bg-green-500 text-white'
      case 'SHORT': return 'bg-red-500 text-white'
      default: return 'bg-gray-600 text-gray-300'
    }
  }

  // Get user-friendly action text
  const getActionText = (action: string) => {
    switch (action) {
      case 'LONG': return 'BUY CALL'
      case 'SHORT': return 'BUY PUT'
      default: return 'WAIT'
    }
  }

  if (isLoading && tickers.length === 0) {
    return (
      <div className="min-h-screen bg-black flex items-center justify-center">
        <div className="text-center">
          <div className="inline-block animate-spin rounded-full h-12 w-12 border-b-2 border-cyan-400 mb-4"></div>
          <div className="text-white text-xl">Loading...</div>
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="min-h-screen bg-black flex items-center justify-center">
        <div className="text-center">
          <div className="text-red-400 text-xl mb-2">Unable to Load Data</div>
          <div className="text-gray-500">{error.message}</div>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-black p-4">
      {/* Header */}
      <div className="flex justify-between items-center mb-6">
        <div className="flex items-center gap-4">
          <div className={`w-3 h-3 rounded-full ${
            marketStatus === 'Open' ? 'bg-green-400 animate-pulse' :
            marketStatus === 'Closed' ? 'bg-red-400' : 'bg-yellow-400'
          }`} />
          <span className={`font-medium ${
            marketStatus === 'Open' ? 'text-green-400' :
            marketStatus === 'Closed' ? 'text-red-400' : 'text-yellow-400'
          }`}>
            {marketStatus.toUpperCase()}
          </span>
          <span className="text-gray-500">{currentTime.toLocaleTimeString()}</span>
          {/* [backend 2026-06-13] A12: green LIVE only when a fresh WS trade actually backs a price.
              A connected socket with no trades (weekends/off-hours) is "delayed", not LIVE — never
              paint green over a Friday close on a Saturday. wsFresh tracks any ticker with a WS trade
              inside the same 60s window the per-card price logic uses; currentTime drives re-eval. */}
          {(() => {
            const wsFresh =
              wsConnected &&
              Array.from(livePrices.values()).some(
                (d) => currentTime.getTime() - d.lastUpdate < 60000
              )
            if (wsFresh) {
              return (
                <span className="flex items-center gap-1 text-xs text-green-500">
                  <span className="w-1.5 h-1.5 rounded-full bg-green-500 animate-pulse"></span>
                  LIVE
                </span>
              )
            }
            return (
              <span className="flex items-center gap-1 text-xs text-gray-500">
                <span className="w-1.5 h-1.5 rounded-full bg-gray-500"></span>
                {wsConnected ? 'DELAYED' : 'OFFLINE'}
              </span>
            )
          })()}
          <button
            onClick={() => router.push('/replay')}
            className="ml-4 px-3 py-1 bg-purple-500/20 text-purple-400 hover:bg-purple-500/30 rounded-lg text-sm font-medium transition-colors"
          >
            Replay Mode
          </button>
        </div>
        <div className="text-right">
          {tradingData?.session && (
            <span className={`px-3 py-1 rounded-full text-sm font-medium ${
              tradingData.session === 'late'
                ? 'bg-green-500/20 text-green-400'
                : 'bg-yellow-500/20 text-yellow-400'
            }`}>
              {tradingData.session === 'late' ? '🎯 Late session — higher accuracy' : '⏳ Early session — lower accuracy'}
            </span>
          )}
        </div>
      </div>

      {/* Ticker Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {tickers.map(ticker => (
          <div
            key={ticker.symbol}
            onClick={() => router.push(`/ticker/${ticker.symbol}`)}
            className={`cursor-pointer border rounded-xl p-5 transition-all hover:scale-[1.02] ${getActionStyle(ticker.action)}`}
          >
            {/* Header */}
            <div className="flex justify-between items-start mb-4">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-2xl font-bold text-white">{ticker.symbol}</h2>
                </div>
                <div
                  className={`text-3xl font-light mt-1 transition-all duration-200 ${
                    ticker.priceFlash === 'up' ? 'text-green-400 scale-105' :
                    ticker.priceFlash === 'down' ? 'text-red-400 scale-105' :
                    'text-white'
                  }`}
                  style={{
                    textShadow: ticker.priceFlash ? '0 0 8px currentColor' : 'none'
                  }}
                >
                  {/* Price comes only from the live feed; show a dash when unavailable, never $0.00 */}
                  {ticker.price != null ? `$${ticker.price.toFixed(2)}` : '—'}
                </div>
                {/* Change% only from the polygon feed; dash when unavailable, never green 0.00% */}
                {ticker.changePercent != null ? (
                  <div className={`text-sm ${ticker.changePercent >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                    {ticker.changePercent >= 0 ? '▲' : '▼'} {Math.abs(ticker.changePercent).toFixed(2)}%
                  </div>
                ) : (
                  <div className="text-sm text-gray-600">—</div>
                )}
                {/* Faint timestamp showing last update */}
                {ticker.lastUpdate && (
                  <div className="text-[10px] text-gray-600 mt-0.5 font-mono">
                    {new Date(ticker.lastUpdate).toLocaleTimeString('en-US', {
                      hour: '2-digit',
                      minute: '2-digit',
                      second: '2-digit',
                      hour12: false
                    })}
                  </div>
                )}
              </div>
              <div className={`px-4 py-2 rounded-lg font-bold text-lg ${getActionBadge(ticker.action)}`}>
                {getActionText(ticker.action)}
              </div>
            </div>

            {/* Signal box — gated. A confident BUY/PUT renders ONLY when the model is loaded,
                the action is a real trade, and the active probability is a finite number.
                Otherwise an explicit NO-TRADE / model-unavailable state (ModelCarousel idiom). */}
            {(() => {
              const signalReady =
                ticker.modelsLoaded &&
                ticker.action !== 'NO_TRADE' &&
                isFiniteNum(ticker.activeProbability)

              if (!signalReady) {
                // Model down vs genuine NO_TRADE are visually distinct.
                const modelDown = !ticker.modelsLoaded
                return (
                  <div className="mb-4 rounded-lg p-3 border border-gray-700 bg-gray-900/40 text-center">
                    <div className="text-gray-400 font-medium">
                      {modelDown ? 'Model unavailable' : 'NO TRADE'}
                    </div>
                    <div className="text-gray-600 text-xs mt-1">
                      {modelDown
                        ? 'No prediction — V6 model not loaded on the ML server'
                        : 'Neutral zone (25–75%) — wait for a clearer signal'}
                    </div>
                  </div>
                )
              }

              // Drive direction/confidence off the active-target probability (B when 11AM
              // price present, else A) — chosen by the API, not recomputed here.
              const prob = ticker.activeProbability as number
              const isBullish = prob >= 0.5
              const confidence = Math.round(Math.max(prob, 1 - prob) * 100)
              const direction: 'BULLISH' | 'BEARISH' = isBullish ? 'BULLISH' : 'BEARISH'
              const actionLabel = isBullish ? 'BUY CALL' : 'BUY PUT'
              const bgColor = isBullish ? 'bg-green-900/40 border-green-500/50' : 'bg-red-900/40 border-red-500/50'
              const textColor = isBullish ? 'text-green-400' : 'text-red-400'
              const isLateB = ticker.activeTarget === 'B' && ticker.price11am != null

              // Lock signal and check for flip (late-session active-target signals only)
              if (ticker.session === 'late') {
                lockSignal(ticker.symbol, direction, confidence)
              }
              const flipped = ticker.session === 'late' ? hasSignalFlipped(ticker.symbol, direction) : null

              return (
                <div className="mb-4 space-y-2">
                  {ticker.session === 'early' && (
                    <div className="p-2 bg-yellow-500/10 border border-yellow-500/30 rounded text-xs text-center">
                      <span className="text-yellow-400">⏳ Early session — lower accuracy</span>
                      <div className="text-yellow-300/70">Wait for 11 AM for higher confidence signals</div>
                    </div>
                  )}
                  <div className={`rounded-lg p-3 border ${bgColor}`}>
                    {flipped && (
                      <div className="mb-2 p-2 bg-yellow-500/20 border border-yellow-500/50 rounded text-xs">
                        <div className="text-yellow-400 font-bold">Signal Updated</div>
                        <div className="text-yellow-300">Model recalculated with new price data</div>
                      </div>
                    )}
                    <div className={`text-center py-2 mb-2 rounded ${isBullish ? 'bg-green-500/20' : 'bg-red-500/20'}`}>
                      <span className={`text-lg font-bold ${textColor}`}>{actionLabel}</span>
                    </div>
                    <div className="text-center text-gray-300 text-sm mb-2">
                      {isLateB ? (
                        <>
                          Close will be <span className={textColor}>{isBullish ? 'above' : 'below'}</span> ${ticker.price11am!.toFixed(2)}
                          <div className="text-gray-500 text-xs">(11 AM price)</div>
                        </>
                      ) : ticker.todayOpen != null ? (
                        <>
                          Close will be <span className={textColor}>{isBullish ? 'above' : 'below'}</span> ${ticker.todayOpen.toFixed(2)}
                          <div className="text-gray-500 text-xs">(open price)</div>
                        </>
                      ) : (
                        <>Price expected to {isBullish ? 'rise' : 'fall'}</>
                      )}
                    </div>
                    <div className="flex items-center justify-center gap-2">
                      <span className={`text-2xl font-bold ${textColor}`}>{confidence}%</span>
                      <span className="text-gray-500 text-xs">probability</span>
                    </div>
                  </div>
                  {ticker.session === 'early' && (
                    <div className="p-2 bg-gray-800/50 rounded border border-gray-700">
                      <TargetBCountdown />
                    </div>
                  )}
                </div>
              )
            })()}

            {/* Backtest accuracy + reason. This is the gate-verified extreme-bucket number from
                the MANIFEST via /api/v2/models (source:'manifest') — a BACKTEST number, NOT live.
                Labeled "backtest" so it is never conflated with the "X% live (N)" ledger number
                in the track-record strip below. "accuracy unavailable" when missing — never a literal. */}
            <div className="space-y-2 pt-3 border-t border-gray-800">
              <div className="flex justify-between items-center">
                <span className="text-gray-500 text-xs">
                  Backtest accuracy
                  {ticker.session && (
                    <span className="text-gray-600"> ({ticker.session})</span>
                  )}
                </span>
                {ticker.accuracy != null ? (
                  <span className="text-cyan-400 font-bold text-sm">
                    {Math.round(ticker.accuracy * 100)}%
                    <span className="ml-1 text-[10px] text-amber-500 font-normal">backtest</span>
                  </span>
                ) : (
                  <span className="text-gray-500 text-xs">accuracy unavailable</span>
                )}
              </div>
              {ticker.accuracy != null && ticker.accuracyEvalWindow && (
                <div className="text-[10px] text-gray-600 text-right font-mono">
                  eval {ticker.accuracyEvalWindow}
                </div>
              )}
              {ticker.reason && (
                <div className="text-gray-400 text-sm">{ticker.reason}</div>
              )}
            </div>

          </div>
        ))}
      </div>

      {/* Model Carousel - Intraday/Swing Multi-Timeframe View */}
      <div className="mt-6 grid grid-cols-1 lg:grid-cols-3 gap-4">
        <ModelCarousel ticker="SPY" />
        <ModelCarousel ticker="QQQ" />
        <ModelCarousel ticker="IWM" />
      </div>

      {/* Northstar Phase Pipeline */}
      <div className="mt-6">
        <NorthstarPanel />
      </div>

      {/* Live track record (council fix R13). OVERALL only — the LIVE ledger win rate from
          /api/v2/predictions/winrate, a different provenance from the per-card backtest accuracy.
          - n=0 -> honest muted "building" note (the ledger is "backtest, not live" until Monday's
            first resolved signals); a real percentage would be fabricated, so we never show one.
          - 0<n<10 (LIVE_MIN_N) -> "building track record (N signals)" via liveWinRateLabel.
          - n>=10 -> "Live track record: X% live (correct/n)".
          On fetch failure (winRate === null) we render nothing. */}
      {winRate && (() => {
        const overallLabel = liveWinRateLabel(winRate.overall)
        return (
          <div className="mt-6 flex items-center justify-center gap-2 text-sm">
            {overallLabel ? (
              <>
                <span className="text-gray-500">Live track record:</span>
                <span className="text-emerald-400 font-medium">{overallLabel}</span>
              </>
            ) : (
              <span className="text-gray-600">
                Building live track record — first signals Monday
              </span>
            )}
          </div>
        )
      })()}

      {/* Live SWING tracker (isolated dip-in-uptrend). A THIRD provenance, distinct from both the
          V6 live ledger above and the per-card V6 backtest accuracy:
          - n=0 -> honest muted "building" note (no live swing evidence yet).
          - 0<n<40 (SWING_MIN_N) -> "building track record (N signals)" via swingWinRateLabel.
          - n>=40 -> "X% live (correct/n)".
          On fetch failure (swingWinRate === null) we render nothing. */}
      {swingWinRate && (() => {
        const label = swingWinRateLabel(swingWinRate.overall)
        return (
          <div className="mt-3 flex items-center justify-center gap-2 text-sm">
            <span className="text-gray-500">Dip-in-Uptrend (live swing):</span>
            {label ? (
              <span className="text-sky-400 font-medium">{label}</span>
            ) : (
              <span className="text-gray-600">building track record — needs 40 resolved signals</span>
            )}
          </div>
        )
      })()}

      {/* Footer */}
      <div className="mt-6 text-center text-gray-600 text-sm">
        V6 Intraday + Swing Models • Northstar Pipeline • Click ticker for full analysis
      </div>
    </div>
  )
}
