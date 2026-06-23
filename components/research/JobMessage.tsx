'use client'

import type { Verdict } from '@/types/research'
import VerdictCard from './VerdictCard'

/**
 * JobMessage — owns the rendering of ONE research job in the thread.
 *
 * Phase 0: a job is always an INTAKE verdict (enqueue-only; no worker). We render a single
 * <VerdictCard> showing the returned plan as NOT YET TESTED. No streaming, no stepper.
 *
 * Phase 1 (structured for, not built here): this component will mount `useJobStream(jobId)` and
 * render a <JobProgress> stepper (QUEUED -> leakage audit -> honest backtest) above the card, then
 * swap the INTAKE card for the worker-stamped verdict the hook delivers. Because the verdict is
 * already passed in as a typed `Verdict`, lighting up Phase 1 means feeding the hook's `verdict`
 * here instead of the static INTAKE one — no restructuring of this component or the render path.
 */
export default function JobMessage({ verdict }: { verdict: Verdict }) {
  // Phase 1 will insert <JobProgress stage={...} messages={...} /> here, above the card.
  return (
    <div className="flex justify-start">
      <div className="w-full max-w-[82%]">
        <VerdictCard verdict={verdict} />
      </div>
    </div>
  )
}
