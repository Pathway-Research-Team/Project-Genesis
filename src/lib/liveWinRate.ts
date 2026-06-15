/**
 * Live Prediction Ledger — UI gate + fetch helper (council fix R13, display surface)
 *
 * One shared gate for BOTH the dashboard overall strip and the per-ticker line so the
 * "live, N signals" number is rendered identically everywhere and never duplicated.
 *
 * Honesty rules baked in here (charter "Display fidelity"):
 *  - winRate is null when n=0 (the route null-guards: winRate = n>0 ? correct/n : null),
 *    so a real 0% is distinguishable from "no data". We NEVER coalesce to a 0.5/0/NEUTRAL.
 *  - below LIVE_MIN_N resolved signals we show "building track record (N)", not a
 *    context-free tiny-sample percentage.
 *  - we ALWAYS surface N alongside the percentage so it is never a bare number.
 *
 * This is the LIVE ledger number (source:'live' from /api/v2/predictions/winrate). It is a
 * DIFFERENT provenance from the backtest MANIFEST accuracy served by /api/v2/models — the two
 * are labeled distinctly at every render site ("X% live (N)" vs "backtest 88%").
 *
 * [backend 2026-06-15] Shared live-win-rate gate + fetch for dashboard + ticker card (R13).
 * Reason: GET /api/v2/predictions/winrate was live but consumed by zero UI; surface it honestly.
 * Revisit: stable unless the /winrate response shape changes.
 */

// Below this many RESOLVED live signals we refuse to show a percentage — too small a sample.
export const LIVE_MIN_N = 10

// One bucket of the ledger win-rate response. byTicker/bySession are ARRAYS of these,
// keyed by `scope` (overall -> 'overall'; per-ticker -> 'SPY'; per-session -> 'early'/'late').
// winRate is null when n === 0 (route guards it), so it must stay nullable here.
export type WinRateBucket = {
  scope: string
  n: number
  correct: number
  winRate: number | null
}

// Top-level shape of GET /api/v2/predictions/winrate (route.ts spreads getLiveWinRate()
// then adds source + label). The route emits no query args and returns ALL buckets.
export type WinRateResponse = {
  source: string
  label: string
  overall: WinRateBucket
  byTicker: WinRateBucket[]
  bySession: WinRateBucket[]
}

/**
 * Fetch the live ledger win-rate. Graceful: returns null on a non-ok response or any
 * network/parse failure so callers render nothing extra (never a fabricated fallback).
 */
export async function fetchLiveWinRate(): Promise<WinRateResponse | null> {
  try {
    const res = await fetch('/api/v2/predictions/winrate', { cache: 'no-store' })
    if (!res.ok) return null
    return (await res.json()) as WinRateResponse
  } catch {
    return null
  }
}

/**
 * The single honest label for a win-rate bucket:
 *  - null  -> no live evidence yet (n===0 or no bucket); caller shows nothing or the muted
 *             "backtest, not live" note. A real 0% can never reach here (n>0 implies a value).
 *  - "building track record (N signal[s])" when 0 < n < LIVE_MIN_N — sample too small to score.
 *  - "<pct>% live (correct/n)" when n >= LIVE_MIN_N and winRate is a real number.
 * Always surfaces N so the percentage is never context-free.
 */
export function liveWinRateLabel(b: WinRateBucket | null | undefined): string | null {
  if (!b || b.n === 0) return null
  if (b.n < LIVE_MIN_N) {
    return `building track record (${b.n} signal${b.n === 1 ? '' : 's'})`
  }
  if (b.winRate == null) return null
  return `${Math.round(b.winRate * 100)}% live (${b.correct}/${b.n})`
}
