'use client'

import type { Verdict } from '@/types/research'

/**
 * ResearchRail — collapsible left rail. Lists this user's prior threads (newest first) from
 * GET /api/research/findings (userId resolved server-side from the rd_uid cookie, never the query).
 *
 * HONESTY LAW: rail pills show only the verdict KIND, never a number. A resolved job surfaces its
 * real kind (KILL/WATCHLIST/SURVIVOR); an unresolved one reads NOT YET TESTED (INTAKE). The pill
 * helper + RailEntry deliberately accept only `kind` (not a claim) so a number cannot be lifted
 * into the rail — the sole number-render path stays <VerdictCard>.
 */

function KindPill({ kind }: { kind: Verdict['kind'] }) {
  const label =
    kind === 'INTAKE'
      ? 'NOT YET TESTED'
      : kind === 'SURVIVOR'
        ? 'SURVIVOR'
        : kind === 'WATCHLIST'
          ? 'WATCHLIST'
          : 'KILL'

  const tone =
    kind === 'INTAKE'
      ? 'border-white/15 text-zinc-500'
      : kind === 'SURVIVOR'
        ? 'border-emerald-300/30 text-emerald-300'
        : kind === 'WATCHLIST'
          ? 'border-amber-300/30 text-amber-300'
          : 'border-rose-300/30 text-rose-300'

  return (
    <span
      className={`inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-[9px] uppercase tracking-[0.14em] ${tone}`}
    >
      {label}
    </span>
  )
}

/** A rail entry carries only what the rail is allowed to show: the question, kind, jobId, date. */
export interface RailEntry {
  jobId: string
  question: string
  kind: Verdict['kind']
  createdAt: string
}

/** The two top-level views: the per-user chat thread, and the team-wide Library of prior research. */
export type RailView = 'research' | 'library'

export default function ResearchRail({
  entries,
  collapsed,
  view,
  onViewChange,
  onNewResearch,
  onToggle,
}: {
  entries: RailEntry[]
  collapsed: boolean
  view: RailView
  onViewChange: (view: RailView) => void
  onNewResearch: () => void
  onToggle: () => void
}) {
  if (collapsed) {
    return (
      <aside className="flex w-12 shrink-0 flex-col items-center border-r border-white/10 bg-[#0B0E11] py-4">
        <button
          type="button"
          onClick={onToggle}
          aria-label="Expand rail"
          className="rounded border border-white/15 px-2 py-1 font-mono text-[11px] text-zinc-400 hover:text-white"
        >
          ›
        </button>
      </aside>
    )
  }

  return (
    <aside className="flex w-72 shrink-0 flex-col border-r border-white/10 bg-[#0B0E11]">
      <div className="flex items-center justify-between gap-2 border-b border-white/10 px-4 py-3">
        <button
          type="button"
          onClick={onNewResearch}
          className="rounded border border-white/15 px-2.5 py-1 font-mono text-[11px] uppercase tracking-[0.12em] text-zinc-300 transition hover:border-white/30 hover:text-white"
        >
          + New research
        </button>
        <button
          type="button"
          onClick={onToggle}
          aria-label="Collapse rail"
          className="rounded border border-white/15 px-2 py-1 font-mono text-[11px] text-zinc-400 hover:text-white"
        >
          ‹
        </button>
      </div>

      {/* Two-item view nav: per-user chat thread vs. the team-wide Library of prior research. */}
      <nav className="flex items-center gap-1 border-b border-white/10 px-2 py-2">
        {(['research', 'library'] as const).map((v) => (
          <button
            key={v}
            type="button"
            onClick={() => onViewChange(v)}
            aria-current={view === v ? 'page' : undefined}
            className={`flex-1 rounded px-2.5 py-1.5 font-mono text-[11px] uppercase tracking-[0.12em] transition ${
              view === v
                ? 'border border-white/20 bg-white/[0.04] text-white'
                : 'border border-transparent text-zinc-500 hover:text-zinc-300'
            }`}
          >
            {v === 'research' ? 'Research' : 'Library'}
          </button>
        ))}
      </nav>

      {/* The thread list belongs to the Research view; the Library view manages its own column. */}
      {view === 'research' && (
        <div className="min-h-0 flex-1 overflow-y-auto px-2 py-2">
          {entries.length === 0 ? (
            <p className="px-2 py-3 text-[12px] leading-relaxed text-zinc-600">
              No research yet. Your questions will appear here as intake.
            </p>
          ) : (
            <ul className="flex flex-col gap-1">
              {entries.map((entry) => (
                <li key={entry.jobId}>
                  <div className="rounded-md px-2.5 py-2 hover:bg-white/[0.03]">
                    <p className="truncate text-[13px] leading-snug text-zinc-300">
                      {entry.question || 'Resolved finding'}
                    </p>
                    <div className="mt-1.5 flex items-center justify-between gap-2">
                      <KindPill kind={entry.kind} />
                      <span className="font-mono text-[10px] text-zinc-600">
                        {entry.createdAt.slice(0, 10)}
                      </span>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {view === 'library' && (
        <div className="min-h-0 flex-1 overflow-y-auto px-4 py-3">
          <p className="text-[12px] leading-relaxed text-zinc-600">
            Team-wide prior research. Browse what's been tested in the main column.
          </p>
        </div>
      )}
    </aside>
  )
}
