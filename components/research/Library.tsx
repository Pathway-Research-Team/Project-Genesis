'use client'

import type { CatalogEntry } from '@/hooks/useCatalog'
import { useCatalog } from '@/hooks/useCatalog'

/**
 * Library — the TEAM-WIDE "prior research" view: a browsable list of everything that's been tested,
 * newest-first (the API already orders by tested_on). Shared knowledge, not per-user threads.
 *
 * ============================ THE HONESTY LAW, IN THE LIBRARY ============================
 *
 * The catalog holds TWO kinds of row, split by `source`, and they MUST look different so no one
 * mistakes a memo for a machine verdict:
 *
 *   - source='machine'        carries a REAL audit stamp (auditVerdict + auditStampedAt). Its number
 *     is rendered FUSED to that stamp — and ONLY through <CatalogVerdict>, which re-checks the stamp
 *     exactly like <VerdictCard> does (defense in depth). A machine number never renders without it.
 *
 *   - source='human_audited'  is REFERENCE knowledge, value is null and there is NO stamp. It renders
 *     as a clearly-labelled "human-audited" card: kind badge + title + summary + testedOn + a memo
 *     reference chip — and explicitly NO number, NO fake stamp. A muted "human-audited" tag makes it
 *     visually distinct from a machine-verified result.
 *
 * SINGLE NUMBER PATH: the only component below that reads `entry.value` / `entry.ci` is
 * <CatalogVerdict>, and it withholds the number unless the machine stamp is present. Grep this file
 * for `.value` — it appears only there.
 * =======================================================================================
 */

const KIND_LABEL: Record<CatalogEntry['kind'], string> = {
  KILL: 'KILL',
  WATCHLIST: 'WATCHLIST',
  SURVIVOR: 'SURVIVOR',
  RETRACTED: 'RETRACTED',
}

// Color is the only place color carries meaning, mirroring VerdictCard.
// RETRACTED reads as a withdrawn result: muted grey + struck-through label.
const KIND_TONE: Record<CatalogEntry['kind'], string> = {
  KILL: 'border-rose-300/30 text-rose-300',
  WATCHLIST: 'border-amber-300/30 text-amber-300',
  SURVIVOR: 'border-emerald-300/30 text-emerald-300',
  RETRACTED: 'border-white/15 text-zinc-500 line-through',
}

function KindPill({ kind }: { kind: CatalogEntry['kind'] }) {
  return (
    <span
      className={`inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-[9px] uppercase tracking-[0.14em] ${KIND_TONE[kind]}`}
    >
      {KIND_LABEL[kind]}
    </span>
  )
}

/**
 * SourceTag — the visual fork between the two sources. 'machine' reads "machine-verified" (it will
 * carry a stamp below); 'human_audited' reads "human-audited" in a muted tone, so a memo can never
 * be mistaken for a machine verdict at a glance.
 */
function SourceTag({ source }: { source: CatalogEntry['source'] }) {
  const isMachine = source === 'machine'
  return (
    <span
      className={`inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-[9px] uppercase tracking-[0.14em] ${
        isMachine ? 'border-white/15 text-zinc-400' : 'border-white/10 text-zinc-600'
      }`}
    >
      {isMachine ? 'machine-verified' : 'human-audited'}
    </span>
  )
}

/** A small mono chip for the committed memo path — a repo-file reference, not a link. */
function MemoChip({ memoPath }: { memoPath: string }) {
  return (
    <span className="inline-flex max-w-full items-center gap-1 rounded border border-white/10 bg-white/[0.02] px-1.5 py-0.5 font-mono text-[10px] text-zinc-500">
      <span className="text-zinc-600">memo</span>
      <span className="truncate text-zinc-400">{memoPath}</span>
    </span>
  )
}

/**
 * CatalogVerdict — the ONLY place a catalog number reaches the screen. It carries the SAME stamp
 * guard as <VerdictCard>: the number is rendered only when the entry is a 'machine' row that also
 * carries a valid audit verdict AND an audit stamp. Otherwise the number is WITHHELD — a malformed
 * machine row (number present but stamp missing) renders a hard withheld state, never the number.
 *
 * Renders ONE line, e.g.:
 *   net win 74% · CI [61,84] · leakage-clean · eval 2021-01→2025-12 · stamped 2026-06-19
 */
function CatalogVerdict({ entry }: { entry: CatalogEntry }) {
  const stampMissing =
    entry.source !== 'machine' ||
    (entry.auditVerdict !== 'leakage_clean' && entry.auditVerdict !== 'leakage_found') ||
    !entry.auditStampedAt ||
    entry.value == null

  if (stampMissing) {
    // A machine row missing its stamp (or its number) — the number is withheld, never rendered.
    return (
      <p className="font-mono text-[11px] text-rose-300/80">
        unstamped machine result — number withheld
      </p>
    )
  }

  const ci = entry.ci ? ` · CI [${entry.ci[0]},${entry.ci[1]}]` : ''
  const verdictText = entry.auditVerdict === 'leakage_clean' ? 'leakage-clean' : 'leakage-found'

  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 font-mono text-[12px]">
      <span className="text-zinc-200">
        {entry.metric ? `${entry.metric} ` : ''}
        {entry.value}
        {ci}
      </span>
      <span className="text-zinc-600">·</span>
      <span className="text-zinc-400">{verdictText}</span>
      {entry.evalWindow && (
        <>
          <span className="text-zinc-600">·</span>
          <span className="text-zinc-400">eval {entry.evalWindow}</span>
        </>
      )}
      <span className="text-zinc-600">·</span>
      <span className="text-zinc-600">stamped {entry.auditStampedAt!.slice(0, 10)}</span>
    </div>
  )
}

/** One catalog row. Machine rows carry a stamped number via <CatalogVerdict>; human rows do not. */
function CatalogRow({ entry }: { entry: CatalogEntry }) {
  const isMachine = entry.source === 'machine'

  return (
    <li
      className={`rounded-lg border bg-white/[0.02] p-4 ${
        isMachine ? 'border-white/10' : 'border-white/[0.07]'
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-1">
          <div className="flex flex-wrap items-center gap-2">
            <KindPill kind={entry.kind} />
            <SourceTag source={entry.source} />
          </div>
          <p
            className={`mt-1 text-sm leading-snug ${
              entry.kind === 'RETRACTED' ? 'text-zinc-500 line-through' : 'text-zinc-200'
            }`}
          >
            {entry.title}
          </p>
        </div>
        <span className="shrink-0 font-mono text-[10px] text-zinc-600">
          {entry.testedOn ?? '—'}
        </span>
      </div>

      {entry.summary && (
        <p className="mt-2 whitespace-pre-wrap text-[13px] leading-relaxed text-zinc-400">
          {entry.summary}
        </p>
      )}

      {/* The ONLY number path: machine rows render their stamped number; human rows never do. */}
      {isMachine && (
        <div className="mt-3">
          <CatalogVerdict entry={entry} />
        </div>
      )}

      {entry.memoPath && (
        <div className="mt-3">
          <MemoChip memoPath={entry.memoPath} />
        </div>
      )}
    </li>
  )
}

export default function Library() {
  const { catalog, loading, error } = useCatalog()

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-4 px-5 py-8">
      <p className="font-mono text-[11px] leading-relaxed text-zinc-600">
        Team-wide prior research — everything that's been tested, newest first.{' '}
        <span className="text-zinc-500">machine-verified</span> rows carry a real audit stamp;{' '}
        <span className="text-zinc-500">human-audited</span> rows are committed-memo references with
        no number.
      </p>

      {loading && (
        <p className="font-mono text-[12px] text-zinc-600">Loading the catalog…</p>
      )}

      {error && !loading && (
        <p className="font-mono text-[12px] text-rose-300">{error}</p>
      )}

      {!loading && !error && catalog.length === 0 && (
        <p className="text-[13px] leading-relaxed text-zinc-600">
          The catalog is empty. Tested research will appear here as it's audited.
        </p>
      )}

      {!loading && !error && catalog.length > 0 && (
        <ul className="flex flex-col gap-3">
          {catalog.map((entry) => (
            <CatalogRow key={entry.id} entry={entry} />
          ))}
        </ul>
      )}
    </div>
  )
}
