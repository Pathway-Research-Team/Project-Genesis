'use client'

import { useState } from 'react'
import { readResponseJson } from '@/lib/researchFetch'

/**
 * Onboarding — the "what should we call you?" gate.
 *
 * A single input, Enter to continue. On submit it POSTs to /api/research/session, which mints a
 * server-trusted userId and sets the HttpOnly `rd_uid` cookie (the cookie is the real principal;
 * the name is cosmetic). On success we reload — the server shell re-reads the cookie and renders
 * the app. The browser never reads the cookie; identity is entirely server-resolved.
 */
export default function Onboarding() {
  const [name, setName] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit() {
    const displayName = name.trim()
    if (!displayName || submitting) return

    setSubmitting(true)
    setError(null)
    try {
      const res = await fetch('/api/research/session', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ displayName }),
      })
      const data = await readResponseJson<{ userId: string }>(res)

      if (!res.ok || !data.userId) {
        throw new Error(data.error || `Could not start a session (HTTP ${res.status})`)
      }

      // The session cookie is now set by the server. Reload so the server shell reads rd_uid
      // and renders <ResearchApp/> with this user's findings.
      window.location.reload()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start a session')
      setSubmitting(false)
    }
  }

  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-[#0B0E11] px-6">
      <div className="w-full max-w-md">
        <p className="font-mono text-[11px] uppercase tracking-[0.28em] text-zinc-600">
          Research Desk
        </p>
        <h1 className="mt-3 text-2xl font-semibold tracking-tight text-zinc-100">
          What should we call you?
        </h1>
        <p className="mt-2 text-sm leading-relaxed text-zinc-500">
          A display name to label your research. It is cosmetic — your identity is handled by a
          secure session, not your name.
        </p>

        <div className="mt-6 flex items-center gap-3 rounded-lg border border-white/12 bg-white/[0.02] px-3 py-2 focus-within:border-white/25">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault()
                void submit()
              }
            }}
            autoFocus
            maxLength={80}
            placeholder="Your name"
            className="w-full bg-transparent py-1 text-sm text-zinc-100 outline-none placeholder:text-zinc-600"
          />
          <button
            type="button"
            onClick={() => void submit()}
            disabled={!name.trim() || submitting}
            className="shrink-0 rounded border border-white/15 px-3 py-1.5 font-mono text-[12px] uppercase tracking-[0.12em] text-zinc-300 transition hover:border-white/30 hover:text-white disabled:cursor-not-allowed disabled:opacity-40"
          >
            {submitting ? 'Starting' : 'Continue'}
          </button>
        </div>

        {error && <p className="mt-3 font-mono text-[11px] text-rose-300">{error}</p>}
      </div>
    </main>
  )
}
