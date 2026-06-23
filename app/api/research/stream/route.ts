/**
 * Research Desk — SSE progress stream (the RENDER-ONLY half of the boundary).
 * GET /api/research/stream?jobId=   (text/event-stream; rd_uid-cookie owned)
 *
 * Per 03_FRONTEND_INTEGRATION.md §3: the server POLLS research_progress (~1s) and emits the rows
 * the worker already wrote via the CRON_SECRET-guarded callback. It NEVER computes a verdict and
 * NEVER fabricates a number — a 'verdict' event forwards the stamped finding the callback persisted,
 * verbatim. No generateText, no defaults.
 *
 * SSE event schema (each event carries `id:` = monotonic progress-row id = Last-Event-ID):
 *   event: queued   data: { jobId, position }                       (stage 'queued')
 *   event: running  data: { jobId, stage, message }                 (stage 'leakage_audit' | 'honest_backtest')
 *   event: verdict  data: { jobId, verdict: <stamped resolved Verdict> }   (stage 'verdict' -> getFinding)
 *   event: error    data: { jobId, message }                        (stage 'error', then CLOSE)
 *   event: done     data: { jobId }                                 (stage 'done', then CLOSE)
 *
 * OWNERSHIP: the jobId must belong to the rd_uid principal. We verify membership via
 * listFindingsByUser(userId) (the user's own jobs) — a user may only stream their own job.
 *
 * [backend 2026-06-23] Research-desk SSE stream (Phase 1): tails worker-written progress only.
 * Reason: progress must reach the browser as a resumable Last-Event-ID stream that forwards
 *   stamped findings verbatim — the stream is a reader, never a writer or a verdict computer.
 * Revisit: swap the ~1s poll for LISTEN/NOTIFY if poll load matters once the worker is live.
 */
import { cookies, headers } from 'next/headers'
import { researchLifecycleRepo } from '@/repositories'
import type { ProgressRow } from '@/repositories'

export const dynamic = 'force-dynamic'
export const runtime = 'nodejs'

const COOKIE_NAME = 'rd_uid'
const POLL_MS = 1000
const HEARTBEAT_MS = 15_000
const MAX_OPEN_MS = 5 * 60 * 1000 // cap total open time; a hung job reconnects (Last-Event-ID resumes)

/** A numeric string is a valid Last-Event-ID cursor; anything else (BigInt() would throw) = from start. */
function parseCursor(raw: string | null | undefined): string | null {
  if (raw == null || raw === '') return null
  if (!/^\d+$/.test(raw)) return null
  return raw
}

/** Map a stored progress row to its SSE wire frame ({ event, data }), or null to skip. */
async function frameForRow(
  jobId: string,
  row: ProgressRow
): Promise<{ event: string; data: unknown; terminal: boolean } | null> {
  switch (row.stage) {
    case 'queued':
      return { event: 'queued', data: { jobId, position: 0 }, terminal: false }
    case 'leakage_audit':
    case 'honest_backtest':
      return {
        event: 'running',
        data: { jobId, stage: row.stage, message: row.message },
        terminal: false,
      }
    case 'verdict': {
      // Forward the stamped finding VERBATIM — the stream never computes a verdict.
      const finding = await researchLifecycleRepo.getFinding(jobId)
      if (!finding) return null // verdict row without a persisted finding: skip (callback writes both)
      return { event: 'verdict', data: { jobId, verdict: finding }, terminal: false }
    }
    case 'error':
      return { event: 'error', data: { jobId, message: row.message }, terminal: true }
    case 'done':
      return { event: 'done', data: { jobId }, terminal: true }
    default:
      return null
  }
}

export async function GET(request: Request) {
  // --- AUTH: rd_uid cookie is the principal. ---
  const cookieStore = await cookies()
  const userId = cookieStore.get(COOKIE_NAME)?.value
  if (!userId) {
    return new Response(JSON.stringify({ error: 'No research session — name yourself first' }), {
      status: 401,
      headers: { 'content-type': 'application/json' },
    })
  }

  const url = new URL(request.url)
  const jobId = url.searchParams.get('jobId')
  if (!jobId) {
    return new Response(JSON.stringify({ error: 'jobId is required' }), {
      status: 400,
      headers: { 'content-type': 'application/json' },
    })
  }

  // --- OWNERSHIP: the jobId must be one of this user's own jobs. ---
  const ownJobs = await researchLifecycleRepo.listFindingsByUser(userId)
  const owns = ownJobs.some((j) => j.jobId === jobId)
  if (!owns) {
    return new Response(JSON.stringify({ error: 'not your job' }), {
      status: 404, // 404 (not 403) — don't leak existence of another user's job
      headers: { 'content-type': 'application/json' },
    })
  }

  // --- Resume cursor: Last-Event-ID header, else ?lastEventId=, validated numeric (else from start). ---
  const hdrs = await headers()
  const lastEventIdHeader = hdrs.get('last-event-id')
  let cursor = parseCursor(lastEventIdHeader ?? url.searchParams.get('lastEventId'))

  const encoder = new TextEncoder()
  const signal = request.signal

  const stream = new ReadableStream<Uint8Array>({
    async start(controller) {
      let closed = false
      const openedAt = Date.now()

      const safeEnqueue = (chunk: string): boolean => {
        if (closed) return false
        try {
          controller.enqueue(encoder.encode(chunk))
          return true
        } catch {
          return false
        }
      }

      const close = () => {
        if (closed) return
        closed = true
        clearInterval(heartbeat)
        try {
          controller.close()
        } catch {
          // already closed
        }
      }

      // Client disconnect: stop polling, release the stream.
      const onAbort = () => close()
      if (signal.aborted) {
        close()
        return
      }
      signal.addEventListener('abort', onAbort)

      // Heartbeat comment keeps proxies/clients from idling the connection out.
      const heartbeat = setInterval(() => {
        safeEnqueue(`: ping\n\n`)
      }, HEARTBEAT_MS)

      // Initial comment so the client sees the stream open immediately.
      safeEnqueue(`: stream open\n\n`)

      try {
        // Poll loop: emit new rows since the cursor, advance the cursor, until terminal/abort/cap.
        // eslint-disable-next-line no-constant-condition
        while (!closed) {
          if (Date.now() - openedAt > MAX_OPEN_MS) {
            // Graceful cap: close so a still-running job reconnects (Last-Event-ID resumes cleanly).
            break
          }

          const rows = await researchLifecycleRepo.listProgressSince(jobId, cursor)
          for (const row of rows) {
            const frame = await frameForRow(jobId, row)
            // Always advance the cursor past every row we have seen (even skipped ones) so a
            // null-finding 'verdict' row isn't re-polled forever.
            cursor = row.id
            if (!frame) continue
            const payload =
              `id: ${row.id}\n` +
              `event: ${frame.event}\n` +
              `data: ${JSON.stringify(frame.data)}\n\n`
            if (!safeEnqueue(payload)) {
              close()
              break
            }
            if (frame.terminal) {
              close()
              break
            }
          }

          if (closed) break
          await new Promise((r) => setTimeout(r, POLL_MS))
        }
      } catch {
        // DB/poll failure: surface an error event then close (never fabricate a verdict).
        safeEnqueue(`event: error\ndata: ${JSON.stringify({ jobId, message: 'stream error' })}\n\n`)
      } finally {
        signal.removeEventListener('abort', onAbort)
        close()
      }
    },
  })

  return new Response(stream, {
    status: 200,
    headers: {
      'content-type': 'text/event-stream; charset=utf-8',
      'cache-control': 'no-cache, no-transform',
      connection: 'keep-alive',
      'x-accel-buffering': 'no', // disable proxy buffering so events flush immediately
    },
  })
}
