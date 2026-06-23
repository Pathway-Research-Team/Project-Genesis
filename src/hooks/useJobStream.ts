'use client'

import { useEffect, useRef, useState } from 'react'
import type { Verdict } from '@/types/research'

/**
 * useJobStream — subscribes ONE research job to its live SSE lifecycle and forwards exactly what
 * the worker wrote to Supabase. Per 03_FRONTEND_INTEGRATION.md §4.2.
 *
 * ============================ THE HONESTY LAW, IN THE HOOK ============================
 *
 * This hook has NO code path that constructs a Verdict. The `verdict` it returns is set ONLY from
 * the payload of a server-sent `verdict` event (`payload.verdict`), passed through UNTOUCHED — it
 * is never built, defaulted, inferred, or synthesized from progress/status. The only other state
 * it owns is `stage` (a lifecycle enum) and `messages` (the worker's short status lines), neither
 * of which can carry a number to the screen. The single number-render path remains <VerdictCard>,
 * which independently re-checks the machine stamp.
 *
 * Concretely, the ONLY assignment to `verdict` in this file is `setVerdict(payload.verdict)` inside
 * the `verdict` listener. Grep this file for `setVerdict(` — there is exactly one call, and its
 * argument is the server payload, never a literal/constructed object.
 * =====================================================================================
 *
 * Resume semantics: EventSource auto-sends `Last-Event-ID` (the monotonic progress-row id carried
 * on each event's `id:`) when the browser transparently reconnects a dropped stream — so we rely on
 * the platform for resume and never refetch or replay here. The EventSource is closed on the
 * terminal `done`/`error` events and on unmount.
 *
 * Null-safety: a null/undefined/empty jobId is a no-op (no EventSource is opened); the hook idles
 * at `stage:'idle'` with no messages and no verdict.
 */

/** The lifecycle stage the hook surfaces to the UI. */
export type JobStreamStage =
  | 'idle' // no jobId yet, or no worker has posted progress
  | 'queued'
  | 'leakage_audit'
  | 'honest_backtest'
  | 'done'
  | 'error'

export interface UseJobStreamResult {
  stage: JobStreamStage
  /** The worker's short status lines, in arrival order. Never a number. */
  messages: string[]
  /** Set ONLY from a server `verdict` event payload — the hook constructs no Verdict itself. */
  verdict: Verdict | null
}

/** Shape of each SSE payload as JSON (the `data:` line), parsed defensively. */
interface RunningPayload {
  stage?: 'leakage_audit' | 'honest_backtest'
  message?: string
}
interface VerdictPayload {
  verdict?: Verdict
}
interface ErrorPayload {
  message?: string
}

export function useJobStream(jobId: string | null | undefined): UseJobStreamResult {
  const [stage, setStage] = useState<JobStreamStage>('idle')
  const [messages, setMessages] = useState<string[]>([])
  const [verdict, setVerdict] = useState<Verdict | null>(null)

  // Hold the live EventSource so we can close it on terminal events / unmount.
  const sourceRef = useRef<EventSource | null>(null)

  useEffect(() => {
    // Null/undefined/empty jobId -> no-op. Reset to idle so a cleared job doesn't show stale state.
    if (!jobId) {
      setStage('idle')
      setMessages([])
      setVerdict(null)
      return
    }

    // Fresh subscription for this jobId.
    setStage('queued')
    setMessages([])
    setVerdict(null)

    const es = new EventSource(`/api/research/stream?jobId=${encodeURIComponent(jobId)}`)
    sourceRef.current = es

    const pushMessage = (msg?: string) => {
      if (!msg) return
      setMessages((prev) => [...prev, msg])
    }

    // event: queued -> { jobId, position }
    es.addEventListener('queued', () => {
      setStage('queued')
    })

    // event: running -> { jobId, stage:'leakage_audit'|'honest_backtest', message }
    es.addEventListener('running', (ev) => {
      const payload = parse<RunningPayload>(ev)
      if (payload?.stage === 'leakage_audit' || payload?.stage === 'honest_backtest') {
        setStage(payload.stage)
      }
      pushMessage(payload?.message)
    })

    // event: verdict -> { jobId, verdict }
    // THE ONLY path that sets `verdict`: pass the server payload through, untouched. The hook does
    // not build, default, or infer a Verdict — it only forwards what the worker stamped.
    es.addEventListener('verdict', (ev) => {
      const payload = parse<VerdictPayload>(ev)
      if (payload?.verdict) {
        setVerdict(payload.verdict)
      }
    })

    // event: error -> { jobId, message } (terminal)
    es.addEventListener('error', (ev) => {
      // A native EventSource error (no data) also lands here; only surface a worker message if present.
      const payload = parse<ErrorPayload>(ev)
      pushMessage(payload?.message)
      setStage('error')
      es.close()
      sourceRef.current = null
    })

    // event: done -> { jobId } (stream closes)
    es.addEventListener('done', () => {
      setStage('done')
      es.close()
      sourceRef.current = null
    })

    return () => {
      es.close()
      sourceRef.current = null
    }
  }, [jobId])

  return { stage, messages, verdict }
}

/** Defensive JSON parse of an SSE event's `data:` line. Returns null on absent/invalid JSON. */
function parse<T>(ev: Event): T | null {
  const data = (ev as MessageEvent).data
  if (typeof data !== 'string' || data.length === 0) return null
  try {
    return JSON.parse(data) as T
  } catch {
    return null
  }
}
