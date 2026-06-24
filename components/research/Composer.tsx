'use client'

import { useState } from 'react'
import type { Verdict } from '@/types/research'
import { readResponseJson } from '@/lib/researchFetch'

interface ChatResponse {
  jobId: string
  status: 'INTAKE'
  plan: string
}

/**
 * Composer — bottom-pinned textarea. Enter to send, Shift+Enter for a newline.
 *
 * On send it POSTs the question to the enqueue-only `/api/research/chat` (identity comes from the
 * HttpOnly rd_uid cookie server-side; the browser never sees it). The route returns a `jobId`,
 * `status:'INTAKE'`, and a research `plan` — and NEVER a number. The composer hands the returned
 * INTAKE verdict up to the parent, which appends the user message + the job message.
 */
export default function Composer({
  onSubmitted,
}: {
  onSubmitted: (question: string, verdict: Verdict) => void
}) {
  const [value, setValue] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function send() {
    const question = value.trim()
    if (!question || sending) return

    setSending(true)
    setError(null)
    try {
      const res = await fetch('/api/research/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question }),
      })
      const data = await readResponseJson<ChatResponse>(res)

      if (!res.ok || !data.jobId) {
        throw new Error(data.error || `Could not enqueue the question (HTTP ${res.status})`)
      }

      // Construct the INTAKE verdict from the contract. By the type system, this arm has no
      // `claim` field — no number can be attached here.
      const verdict: Verdict = {
        kind: 'INTAKE',
        jobId: data.jobId,
        question,
        plan: data.plan ?? '',
        createdAt: new Date().toISOString(),
      }

      setValue('')
      onSubmitted(question, verdict)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not enqueue the question')
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="border-t border-white/10 bg-[#0B0E11] px-5 py-4">
      <div className="mx-auto w-full max-w-3xl">
        {error && <p className="mb-2 font-mono text-[11px] text-rose-300">{error}</p>}
        <div className="flex items-end gap-3 rounded-lg border border-white/12 bg-white/[0.02] px-3 py-2 focus-within:border-white/25">
          <textarea
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault()
                void send()
              }
            }}
            rows={1}
            placeholder="Ask the research desk to test a strategy…"
            className="max-h-40 min-h-[24px] w-full resize-none bg-transparent py-1 text-sm leading-relaxed text-zinc-100 outline-none placeholder:text-zinc-600"
          />
          <button
            type="button"
            onClick={() => void send()}
            disabled={!value.trim() || sending}
            className="shrink-0 rounded border border-white/15 px-3 py-1.5 font-mono text-[12px] uppercase tracking-[0.12em] text-zinc-300 transition hover:border-white/30 hover:text-white disabled:cursor-not-allowed disabled:opacity-40"
          >
            {sending ? 'Sending' : 'Send'}
          </button>
        </div>
        <p className="mt-2 font-mono text-[10px] text-zinc-600">
          Enter to send · Shift+Enter for newline · captured as intake only
        </p>
      </div>
    </div>
  )
}
