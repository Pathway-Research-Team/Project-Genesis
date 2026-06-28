/**
 * Dip-in-Uptrend swing tracker — UI fetch + label (isolated live tracker, display surface).
 *
 * Mirrors src/lib/liveWinRate.ts but for the SWING tracker, with a higher honesty floor
 * (SWING_MIN_N = 40, the prosecutor's statistical-power floor). The label is deliberately
 * distinct from the V6 live ledger label so the two provenances are never conflated on screen.
 *
 * Honesty rules (charter "Display fidelity"):
 *  - winRate is null when n=0 (the repo null-guards it) so a real 0% is distinguishable from
 *    "no data". We NEVER coalesce to a fabricated 0.5 / 0 / NEUTRAL.
 *  - below SWING_MIN_N resolved signals we show "building track record (N)", not a tiny-sample %.
 *  - N is always surfaced alongside the percentage.
 *
 * [backend 2026-06-16] Swing live-win-rate fetch + honest label for the dashboard tile.
 * Reason: GET /api/v2/swing/winrate needs a single honest render gate, distinct from V6.
 * Revisit: stable unless the /api/v2/swing/winrate response shape changes.
 */

// Statistical-power floor — must match SWING_MIN_N in src/lib/swingLedger.ts (server side).
export const SWING_MIN_N = 40

export type SwingWinRateBucket = {
  scope: string
  n: number
  correct: number
  winRate: number | null
  firstSignalDate: string | null
  lastSignalDate: string | null
}

export type SwingWinRateResponse = {
  source: string
  ruleVersion: string
  minN: number
  building: boolean
  label: string
  overall: SwingWinRateBucket
  byTicker: SwingWinRateBucket[]
}

/**
 * Fetch the live swing win-rate. Graceful: returns null on a non-ok response or any
 * network/parse failure so the tile renders nothing extra (never a fabricated fallback).
 */
export async function fetchSwingWinRate(): Promise<SwingWinRateResponse | null> {
  try {
    const res = await fetch('/api/v2/swing/winrate', { cache: 'no-store' })
    if (!res.ok) return null
    return (await res.json()) as SwingWinRateResponse
  } catch {
    return null
  }
}

/**
 * The single honest label for the swing overall bucket:
 *  - null  -> no live evidence yet (n===0); caller shows the muted "building" empty state.
 *  - "building track record (N signal[s])" when 0 < n < SWING_MIN_N — sample too small to score.
 *  - "<pct>% live (correct/n)" when n >= SWING_MIN_N and winRate is a real number.
 */
export function swingWinRateLabel(b: SwingWinRateBucket | null | undefined): string | null {
  if (!b || b.n === 0) return null
  if (b.n < SWING_MIN_N) {
    return `building track record (${b.n} signal${b.n === 1 ? '' : 's'})`
  }
  if (b.winRate == null) return null
  return `${Math.round(b.winRate * 100)}% live (${b.correct}/${b.n})`
}
