'use client'

import type { Verdict } from '@/types/research'
import { useJobStream } from '@/hooks/useJobStream'
import VerdictCard from './VerdictCard'
import JobProgress from './JobProgress'

/**
 * JobMessage — owns the rendering of ONE research job in the thread, across its whole lifecycle.
 *
 * It mounts useJobStream(jobId) and renders, by precedence:
 *   1. A worker-stamped verdict from the live stream (the `verdict` SSE event), OR an initial
 *      finding that is ALREADY resolved (passed in as the `verdict` prop from SSR/findings)
 *      -> <VerdictCard> (the single number-render path; it re-checks the machine stamp).
 *   2. Otherwise, while the worker streams QUEUED/RUNNING progress -> <JobProgress> stepper.
 *   3. Otherwise (a freshly-enqueued job with no worker yet — Phase 0 behaviour preserved) -> the
 *      INTAKE plan card, which simply sits at QUEUED while the stream idles.
 *
 * HONESTY LAW: the streamed verdict comes from the hook, which only ever forwards the server's
 * `verdict` payload (it constructs none). A streamed resolved verdict replaces the stepper; it is
 * still rendered through <VerdictCard>'s stamp guard — there is no other number path.
 *
 * `jobId` is derived from the initial verdict (both arms carry it) so the stream and the initial
 * finding describe the same job.
 */
export default function JobMessage({ verdict: initialVerdict }: { verdict: Verdict }) {
  const jobId = initialVerdict.jobId
  const { stage, messages, verdict: streamedVerdict } = useJobStream(jobId)

  // A resolved verdict — from the live stream (preferred, it's the freshest) or already resolved
  // at first paint — renders through the one number path. INTAKE is NOT "resolved": it has no claim.
  const resolved =
    streamedVerdict ?? (initialVerdict.kind !== 'INTAKE' ? initialVerdict : null)

  return (
    <div className="flex justify-start">
      <div className="w-full max-w-[82%]">
        {resolved ? (
          <VerdictCard verdict={resolved} />
        ) : stage === 'leakage_audit' || stage === 'honest_backtest' || stage === 'error' ? (
          // The worker is running (or failed): show live progress instead of the static intake plan.
          <JobProgress stage={stage} messages={messages} />
        ) : (
          // Freshly enqueued / no worker yet (idle/queued/done-without-verdict): show the INTAKE
          // plan. Phase 0 behaviour preserved — the stream just idles until a worker posts progress.
          <VerdictCard verdict={initialVerdict} />
        )}
      </div>
    </div>
  )
}
