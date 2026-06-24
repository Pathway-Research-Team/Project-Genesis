'use client'

import { useState } from 'react'
import type { Verdict } from '@/types/research'
import ResearchRail, { type RailEntry, type RailView } from './ResearchRail'
import ChatThread, { type ThreadMessage } from './ChatThread'
import Composer from './Composer'
import Library from './Library'

/**
 * ResearchApp — the two-pane shell (collapsible rail + main column + bottom-pinned composer).
 *
 * Holds the in-memory state of THIS browser session: the thread messages and the rail entries.
 * The rail is seeded server-side (first paint) from GET /api/research/findings; new questions
 * prepend to it as the user works.
 *
 * HONESTY LAW: this component constructs no numbers. The only `Verdict` it ever holds in Phase 0
 * is an INTAKE one handed up from <Composer>, which by type has no `claim`. Numbers reach the
 * screen exclusively through <JobMessage> -> <VerdictCard>.
 */
export default function ResearchApp({
  displayName,
  initialFindings,
}: {
  displayName: string
  /** Server-fetched, newest-first. Phase 0: always INTAKE entries. */
  initialFindings: RailEntry[]
}) {
  const [messages, setMessages] = useState<ThreadMessage[]>([])
  const [railEntries, setRailEntries] = useState<RailEntry[]>(initialFindings)
  const [collapsed, setCollapsed] = useState(false)
  // Which top-level view is showing: the per-user chat thread, or the team-wide Library.
  const [view, setView] = useState<RailView>('research')

  function handleSubmitted(question: string, verdict: Verdict) {
    // Append the user's question + the job (INTAKE) message to the thread.
    setMessages((prev) => [
      ...prev,
      { id: `${verdict.jobId}-q`, role: 'user', text: question },
      { id: `${verdict.jobId}-job`, role: 'job', verdict },
    ])

    // Prepend to the rail (newest first), showing only the verdict kind — never a number.
    if (verdict.kind === 'INTAKE') {
      setRailEntries((prev) => [
        {
          jobId: verdict.jobId,
          question: verdict.question,
          kind: verdict.kind,
          createdAt: verdict.createdAt,
        },
        ...prev,
      ])
    }
  }

  function handleNewResearch() {
    setMessages([])
    setView('research')
  }

  return (
    <div className="flex h-screen w-full bg-[#0B0E11] text-zinc-100">
      <ResearchRail
        entries={railEntries}
        collapsed={collapsed}
        view={view}
        onViewChange={setView}
        onNewResearch={handleNewResearch}
        onToggle={() => setCollapsed((c) => !c)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-white/10 px-5 py-3">
          <div>
            <p className="font-mono text-[10px] uppercase tracking-[0.24em] text-zinc-600">
              Research Desk
            </p>
            <p className="text-sm text-zinc-300">{view === 'library' ? 'Library' : 'Intake'}</p>
          </div>
          <span className="font-mono text-[11px] text-zinc-500">{displayName}</span>
        </header>

        {view === 'library' ? (
          // Team-wide prior research. The Library owns its own scroll + fetch; no composer here.
          <div className="min-h-0 flex-1 overflow-y-auto">
            <Library />
          </div>
        ) : (
          // The existing chat flow is fully intact: thread + bottom-pinned composer.
          <>
            <div className="min-h-0 flex-1 overflow-y-auto">
              <ChatThread messages={messages} />
            </div>
            <Composer onSubmitted={handleSubmitted} />
          </>
        )}
      </div>
    </div>
  )
}
