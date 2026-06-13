'use client'

import React, { useEffect, useRef, useState } from 'react'
import { CandleData } from './types'
import { setupCanvas, clearCanvas, calculatePadding, calculatePriceRange, formatVolume } from './canvasRendering'
import { drawPriceGrid, drawTimeGrid } from './gridDrawing'
import { drawCandles, drawVolumeBars } from './candleDrawing'
import { drawPriceLines, drawCurrentPriceLine, drawLowPriceMarker, drawHighPriceMarker, PriceTag } from './priceLines'
import { Crosshair } from './Crosshair'
import { detectFvgPatterns, drawFvgPatterns, findClickedFvg, FvgPattern } from './fvgDrawing'
import { useFvgMLPredictions } from './useFvgMLPredictions'

interface MainChartProps {
  data: CandleData[]
  visibleRange: { start: number; end: number }
  priceScale: number
  timeScale: number
  stopLoss?: number
  entryPoint?: number
  targets?: number[]
  dataTimeframe: string
  displayTimeframe?: string
  onOverlayTagsUpdate: (tags: PriceTag[]) => void
  mousePos: { x: number; y: number } | null
  isPanning: boolean
  showFvg?: boolean
  fvgPercentage?: number
  onFvgCountChange?: (count: number) => void
  onVisibleBarCountChange?: (count: number, visibleData: CandleData[]) => void
  priceOffset?: number
  chartAreaSize?: { width: number; height: number }
  ticker?: string  // For ML predictions
  enableMLPredictions?: boolean  // Toggle ML predictions
  // Range levels for balanced/choppy market structure
  rangeHigh?: number
  rangeLow?: number
  rangeMid?: number
  // Retest levels - where price will retest on range failure
  retestHigh?: number
  retestLow?: number
}

export const MainChart: React.FC<MainChartProps> = ({
  data,
  visibleRange,
  priceScale,
  timeScale,
  stopLoss,
  entryPoint,
  targets = [],
  dataTimeframe,
  displayTimeframe,
  onOverlayTagsUpdate,
  mousePos,
  isPanning,
  showFvg = false,
  fvgPercentage,
  onFvgCountChange,
  onVisibleBarCountChange,
  priceOffset = 0,
  chartAreaSize,
  ticker = 'SPY',
  enableMLPredictions = true,
  rangeHigh,
  rangeLow,
  rangeMid,
  retestHigh,
  retestLow,
}) => {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const volumeCanvasRef = useRef<HTMLCanvasElement>(null)
  const [fvgPatterns, setFvgPatterns] = useState<FvgPattern[]>([])
  const drawnPatternsRef = useRef<FvgPattern[]>([]) // Store the patterns with dot positions after drawing

  // Get ML predictions for FVG patterns
  const patternsWithML = useFvgMLPredictions(
    fvgPatterns,
    data,
    ticker,
    enableMLPredictions && showFvg
  )
  const [chartDimensions, setChartDimensions] = useState({
    chartWidth: 0,
    chartHeight: 0,
    padding: { left: 0, top: 0, right: 0, bottom: 0 },
    minPrice: 0,
    maxPrice: 0,
    priceRange: 0,
    baseWidth: 100,
    visibleData: [] as CandleData[]
  })

  // Use requestAnimationFrame for smooth rendering synchronized with browser paint cycle
  const rafIdRef = useRef<number | null>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    const volumeCanvas = volumeCanvasRef.current
    if (!canvas || !volumeCanvas) return

    // Cancel any pending frame to prevent stale renders
    if (rafIdRef.current) {
      cancelAnimationFrame(rafIdRef.current)
    }

    // Schedule render on next animation frame for smooth updates
    rafIdRef.current = requestAnimationFrame(() => {
      const ctx = setupCanvas(canvas)
      const volCtx = setupCanvas(volumeCanvas)
      if (!ctx || !volCtx) return

      const parentWidth = chartAreaSize?.width || canvas.parentElement?.clientWidth || 800
      const rect = canvas.getBoundingClientRect()
      const volRect = volumeCanvas.getBoundingClientRect()

      clearCanvas(ctx, rect.width, rect.height)
      clearCanvas(volCtx, volRect.width, volRect.height)

    const { padding, gutter, isNarrow } = calculatePadding(parentWidth)
    const chartWidth = rect.width - padding.left - padding.right
    const chartHeight = rect.height - padding.top - padding.bottom
    const volChartHeight = volRect.height - 5

    // [backend 2026-06-13] No data (e.g. Polygon outage) -> bare grid + a centered
    //   "Market data unavailable" label, NOT a blank canvas and NEVER mock candles (council fix A5).
    // Reason: an empty feed must read as "no data", not as a chart that silently rendered nothing.
    // Revisit: stable.
    if (data.length === 0) {
      drawPriceGrid({ ctx, rect, padding, chartWidth, chartHeight, minPrice: 0, maxPrice: 100, priceRange: 100, isNarrow, gutter })
      ctx.save()
      ctx.fillStyle = '#9ca3af'
      ctx.font = isNarrow ? '12px sans-serif' : '14px sans-serif'
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText('Market data unavailable', padding.left + chartWidth / 2, padding.top + chartHeight / 2)
      ctx.restore()
      if (onVisibleBarCountChange) {
        onVisibleBarCountChange(0, [])
      }
      return
    }

    // Calculate viewport size (how many candle slots are visible)
    const viewportSize = visibleRange.end - visibleRange.start

    // Clamp slice indices to valid data bounds
    const clampedStart = Math.max(0, visibleRange.start)
    const clampedEnd = Math.min(data.length, visibleRange.end)
    const visibleData = data.slice(clampedStart, clampedEnd)

    // Allow empty chart when scrolled fully into empty space (just show grid)
    if (visibleData.length === 0) {
      // Still draw grid but no candles
      const { padding, gutter, isNarrow } = calculatePadding(parentWidth)
      drawPriceGrid({ ctx, rect, padding, chartWidth, chartHeight, minPrice: 0, maxPrice: 100, priceRange: 100, isNarrow, gutter })
      return
    }

    // Calculate how many empty slots on each side
    const rightEmptyBars = Math.max(0, visibleRange.end - data.length)
    const leftEmptyBars = Math.max(0, -visibleRange.start)

    // Notify parent of visible bar count and data
    if (onVisibleBarCountChange) {
      onVisibleBarCountChange(visibleData.length, visibleData)
    }

    const { minPrice, maxPrice, priceRange } = calculatePriceRange(visibleData, priceScale, priceOffset)

    // POLICY: baseWidth = viewport size (not visibleData.length) to maintain consistent candle width
    // This prevents candles from stretching when scrolling into empty space
    const baseWidth = viewportSize

    setChartDimensions({
      chartWidth,
      chartHeight,
      padding,
      minPrice,
      maxPrice,
      priceRange,
      baseWidth,
      visibleData
    })

    drawPriceGrid({ ctx, rect, padding, chartWidth, chartHeight, minPrice, maxPrice, priceRange, isNarrow, gutter })
    drawTimeGrid(ctx, volCtx, rect, volRect, padding, chartWidth, chartHeight, volChartHeight, visibleData, dataTimeframe, displayTimeframe, isNarrow)


    // When scrolling right (into future/empty space), rightEmptyBars > 0 and candles stay on left (no offset needed)
    // When scrolling far left (beyond oldest data), leftEmptyBars > 0 and candles shift right
    drawCandles(ctx, visibleData, padding, chartWidth, chartHeight, minPrice, maxPrice, priceRange, baseWidth, 0)

    const volumes = visibleData.map(d => d.volume).filter(v => v > 0)
    const maxVolume = volumes.length > 0 ? Math.max(...volumes) : 0

    drawVolumeBars(volCtx, visibleData, volChartHeight, maxVolume, padding, chartWidth, baseWidth, 0)

    // Draw FVG patterns if enabled
    if (showFvg && data.length >= 3) {
      // Use user-selected percentage or default based on timeframe
      const isMinute = dataTimeframe === '1m' || dataTimeframe === '5m' || dataTimeframe === '15m'
      const defaultGapPct = isMinute ? 0.2 : 0.3
      const minGapPct = fvgPercentage !== undefined ? fvgPercentage : defaultGapPct
      console.log('[FVG Detection] Using minGapPct:', minGapPct, 'fvgPercentage:', fvgPercentage, 'default:', defaultGapPct)
      const options = { minGapPct, maxGapPct: 5.0, recentOnly: false }

      // Detect patterns on FULL dataset so overlays persist across zoom/pan
      const detectedPatterns = detectFvgPatterns(data, options)

      // Merge with existing state to preserve expanded status
      const mergedPatterns = detectedPatterns.map(detected => {
        const existing = fvgPatterns.find(p => p.id === detected.id)
        return existing ? { ...detected, expanded: existing.expanded } : detected
      })

      // Update state if patterns changed
      if (JSON.stringify(mergedPatterns.map(p => p.id)) !== JSON.stringify(fvgPatterns.map(p => p.id))) {
        setFvgPatterns(mergedPatterns)
      }

      // Use patterns with ML predictions for drawing
      const patternsToDrawBase = mergedPatterns.map(p => {
        const withML = patternsWithML.find(pml => pml.id === p.id)
        return withML?.mlPrediction ? { ...p, mlPrediction: withML.mlPrediction } : p
      })

      drawFvgPatterns(ctx, patternsToDrawBase, visibleData, padding, chartWidth, chartHeight, minPrice, maxPrice, priceRange, baseWidth, clampedStart)

      // Store the drawn patterns with their dot positions for click detection
      drawnPatternsRef.current = patternsToDrawBase

      // Notify parent of FVG count
      if (onFvgCountChange) {
        // Count patterns that intersect the visible window (allowing forward extension)
        const gapExtendCandles = 30
        const start = visibleRange.start - gapExtendCandles
        const end = visibleRange.end
        const visibleCount = mergedPatterns.filter(p => p.startIndex >= start && p.startIndex < end).length
        onFvgCountChange(visibleCount)
      }
    } else if (!showFvg && onFvgCountChange) {
      onFvgCountChange(0)
    }

    const tags = drawPriceLines(ctx, rect, padding, chartHeight, minPrice, maxPrice, priceRange, stopLoss, entryPoint, targets, rangeHigh, rangeLow, rangeMid, retestHigh, retestLow)

    const isCurrentPriceVisible = visibleRange.end >= data.length
    const lastCandle = data[data.length - 1]
    const currentTag = drawCurrentPriceLine(ctx, rect, padding, chartHeight, minPrice, maxPrice, priceRange, lastCandle.close, isCurrentPriceVisible)

    if (currentTag) tags.push(currentTag)

    // Draw low price marker (like Webull) - find the candle with lowest low
    let lowestCandleIndex = 0
    let lowestPrice = visibleData[0].low
    visibleData.forEach((candle, index) => {
      if (candle.low < lowestPrice) {
        lowestPrice = candle.low
        lowestCandleIndex = index
      }
    })
    drawLowPriceMarker(ctx, rect, padding, chartHeight, minPrice, maxPrice, priceRange, lowestPrice, chartWidth, baseWidth, lowestCandleIndex)

    // Draw high price marker (like Webull) - find the candle with highest high
    let highestCandleIndex = 0
    let highestPrice = visibleData[0].high
    visibleData.forEach((candle, index) => {
      if (candle.high > highestPrice) {
        highestPrice = candle.high
        highestCandleIndex = index
      }
    })
    drawHighPriceMarker(ctx, rect, padding, chartHeight, minPrice, maxPrice, priceRange, highestPrice, chartWidth, baseWidth, highestCandleIndex)

    volCtx.fillStyle = '#6b7280'
    volCtx.font = isNarrow ? '7px monospace' : '9px monospace'
    volCtx.textAlign = 'center'
    const volLabelX = volRect.width - (gutter / 2)
    volCtx.fillText('Vol', volLabelX, volChartHeight - 18)
    volCtx.fillText(formatVolume(maxVolume), volLabelX, volChartHeight - 6)

    onOverlayTagsUpdate(tags)
    }) // End of requestAnimationFrame callback

    // Cleanup: cancel pending animation frame on unmount or dependency change
    return () => {
      if (rafIdRef.current) {
        cancelAnimationFrame(rafIdRef.current)
      }
    }
  }, [
    data,
    visibleRange,
    priceScale,
    timeScale,
    stopLoss,
    entryPoint,
    targets,
    dataTimeframe,
    onOverlayTagsUpdate,
    showFvg,
    fvgPercentage,
    priceOffset,
    displayTimeframe,
    fvgPatterns,
    patternsWithML,
    chartAreaSize?.width,
    chartAreaSize?.height,
  ])

  const handleCanvasClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!showFvg || isPanning) return

    const canvas = canvasRef.current
    if (!canvas) return

    const rect = canvas.getBoundingClientRect()
    const clickX = e.clientX - rect.left
    const clickY = e.clientY - rect.top

    console.log('[FVG Click] Click at:', { clickX, clickY })
    console.log('[FVG Click] Drawn patterns:', drawnPatternsRef.current.map(p => ({
      id: p.id,
      expanded: p.expanded,
      dotX: (p as any).dotX,
      dotY: (p as any).dotY,
      dotRadius: (p as any).dotRadius
    })))

    // Find if any FVG dot was clicked (use drawn patterns which have dot positions)
    const clickedFvg = findClickedFvg(drawnPatternsRef.current, clickX, clickY)
    console.log('[FVG Click] Clicked FVG:', clickedFvg?.id)

    if (clickedFvg) {
      // Toggle the expanded state
      setFvgPatterns(patterns =>
        patterns.map(p =>
          p.id === clickedFvg.id ? { ...p, expanded: !p.expanded } : p
        )
      )
      console.log('[FVG Click] Toggled expanded state for:', clickedFvg.id)
    }
  }

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%' }}>
      <canvas
        ref={canvasRef}
        style={{ width: '100%', height: 'calc(100% - 80px)', cursor: showFvg ? 'pointer' : 'default' }}
        onClick={handleCanvasClick}
      />
      <canvas ref={volumeCanvasRef} style={{ width: '100%', height: '80px' }} />
      <Crosshair
        mousePos={mousePos}
        visibleData={chartDimensions.visibleData}
        chartWidth={chartDimensions.chartWidth}
        chartHeight={chartDimensions.chartHeight}
        padding={chartDimensions.padding}
        minPrice={chartDimensions.minPrice}
        maxPrice={chartDimensions.maxPrice}
        priceRange={chartDimensions.priceRange}
        baseWidth={chartDimensions.baseWidth}
        isPanning={isPanning}
      />
    </div>
  )
}
