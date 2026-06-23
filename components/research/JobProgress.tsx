import type { JobStreamStage } from '@/hooks/useJobStream'

/**
 * JobProgress — the vertical lifecycle stepper (03_FRONTEND_INTEGRATION.md §2.2):
 *
 *   QUEUED → RUNNING · leakage audit → RUNNING · honest backtest → VERDICT
 *
 * Pure presentational. It is driven entirely by the hook's `stage` + `messages` props — it owns no
 * stream, no job state, and (per the honesty law) renders NO number. The worker's latest status
 * line is shown under the active step only; numbers reach the screen exclusively via <VerdictCard>.
 */

type StepState = 'pending' | 'active' | 'done'

/** The ordered lifecycle steps. `key` aligns to the hook's stage enum; VERDICT has no stage of its own. */
const STEPS: { key: 'queued' | 'leakage_audit' | 'honest_backtest' | 'verdict'; label: string }[] = [
  { key: 'queued', label: 'QUEUED' },
  { key: 'leakage_audit', label: 'RUNNING · leakage audit' },
  { key: 'honest_backtest', label: 'RUNNING · honest backtest' },
  { key: 'verdict', label: 'VERDICT' },
]

/** Map the live stage to a numeric position on the step track (-1 .. 3). */
function stagePosition(stage: JobStreamStage): number {
  switch (stage) {
    case 'queued':
      return 0
    case 'leakage_audit':
      return 1
    case 'honest_backtest':
      return 2
    case 'done':
    case 'error':
      // Terminal: the verdict step is the active/last one (the card replaces the stepper anyway).
      return 3
    case 'idle':
    default:
      return -1
  }
}

function stepState(index: number, position: number, errored: boolean): StepState {
  if (index < position) return 'done'
  if (index === position) return 'active'
  // Once errored, nothing ahead of the failure point is "pending work" — leave it pending visually.
  void errored
  return 'pending'
}

function StepIcon({ state }: { state: StepState }) {
  if (state === 'done') {
    // A check, drawn in monospace text to match the terminal aesthetic (no icon lib).
    return <span className="font-mono text-[12px] leading-none text-emerald-300/80">✓</span>
  }
  if (state === 'active') {
    // A small spinner — the one allowed motion on the research surface (status, not decoration).
    return (
      <span
        aria-hidden
        className="block h-2.5 w-2.5 animate-spin rounded-full border border-white/20 border-t-white/70"
      />
    )
  }
  return <span aria-hidden className="block h-2.5 w-2.5 rounded-full border border-white/15" />
}

export default function JobProgress({
  stage,
  messages,
}: {
  stage: JobStreamStage
  messages: string[]
}) {
  const position = stagePosition(stage)
  const errored = stage === 'error'
  const latestMessage = messages.length > 0 ? messages[messages.length - 1] : null

  return (
    <article className="rounded-lg border border-white/10 bg-white/[0.02] p-4">
      <ol className="flex flex-col gap-3">
        {STEPS.map((step, index) => {
          const state = stepState(index, position, errored)
          const isLast = index === STEPS.length - 1
          const labelTone =
            state === 'done'
              ? 'text-zinc-400'
              : state === 'active'
                ? 'text-zinc-100'
                : 'text-zinc-600'

          return (
            <li key={step.key} className="flex gap-3">
              {/* Icon column + connector line. */}
              <div className="flex flex-col items-center pt-0.5">
                <span className="flex h-3.5 w-3.5 items-center justify-center">
                  <StepIcon state={state} />
                </span>
                {!isLast && (
                  <span
                    aria-hidden
                    className={`mt-1 w-px flex-1 ${
                      state === 'done' ? 'bg-white/15' : 'bg-white/5'
                    }`}
                  />
                )}
              </div>

              {/* Label + (active only) the worker's latest status line. */}
              <div className="min-w-0 flex-1 pb-1">
                <p className={`font-mono text-[11px] uppercase tracking-[0.16em] ${labelTone}`}>
                  {step.label}
                </p>
                {state === 'active' && latestMessage && (
                  <p className="mt-1 truncate text-[12px] leading-snug text-zinc-500">
                    {latestMessage}
                  </p>
                )}
              </div>
            </li>
          )
        })}
      </ol>

      {errored && (
        <p className="mt-3 font-mono text-[11px] text-rose-300">
          Run failed{latestMessage ? ` — ${latestMessage}` : ''}.
        </p>
      )}
    </article>
  )
}
