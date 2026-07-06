'use client'

import { useState } from 'react'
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

// Plain-English meaning of each verdict + source, shown in the opened documentation panel so a
// reader learns the desk's vocabulary while they browse (self-education, per the Library's purpose).
const KIND_MEANING: Record<CatalogEntry['kind'], string> = {
  KILL: 'Tested against the full falsification battery and rejected — it did not beat the controls net of real trading costs.',
  WATCHLIST: 'Promising but not yet proven — it survived some checks but is not (yet) a validated, tradeable edge.',
  SURVIVOR: 'Passed the falsification battery net of real costs — a validated result, still watched as it runs live.',
  RETRACTED: 'A result that was reported earlier and has since been withdrawn — usually because a data leak or bug was found.',
}

const SOURCE_MEANING: Record<CatalogEntry['source'], string> = {
  machine:
    'Machine-verified: the number was produced by the operator worker and carries a real audit stamp — no human typed it in.',
  human_audited:
    'Human-audited: reference knowledge distilled from a committed research memo. No machine number is attached to it.',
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

/**
 * One catalog item. The header is a real <button> that OPENS the item into its own documentation
 * panel, so a user can read the full write-up, learn what the verdict means, and see the provenance —
 * i.e. self-educate. Collapsed, it shows a scannable preview; open, it shows everything.
 *
 * The honesty law is unchanged: the number still reaches the screen ONLY through <CatalogVerdict>
 * (machine rows only, stamp-guarded). Opening a row adds context around that number; it never adds a
 * new number path.
 */
function CatalogRow({ entry }: { entry: CatalogEntry }) {
  const [open, setOpen] = useState(false)
  const isMachine = entry.source === 'machine'
  const panelId = `catalog-doc-${entry.id}`

  return (
    <li
      className={`rounded-lg border bg-white/[0.02] ${
        isMachine ? 'border-white/10' : 'border-white/[0.07]'
      }`}
    >
      {/* Header — click / Enter / Space to open this item's documentation. */}
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-controls={panelId}
        className="flex w-full items-start justify-between gap-3 rounded-lg p-4 text-left transition hover:bg-white/[0.03] focus:outline-none focus-visible:ring-1 focus-visible:ring-white/25"
      >
        {/* Only phrasing content (spans) inside the button — <div>/<p> here is invalid HTML nesting. */}
        <span className="flex min-w-0 flex-col gap-1">
          <span className="flex flex-wrap items-center gap-2">
            <KindPill kind={entry.kind} />
            <SourceTag source={entry.source} />
          </span>
          <span
            className={`mt-1 block text-sm leading-snug ${
              entry.kind === 'RETRACTED' ? 'text-zinc-500 line-through' : 'text-zinc-200'
            }`}
          >
            {entry.title}
          </span>
        </span>
        <span className="flex shrink-0 items-center gap-2">
          <span className="font-mono text-[10px] text-zinc-600">{entry.testedOn ?? '—'}</span>
          <span
            className={`font-mono text-[11px] text-zinc-500 transition-transform ${open ? 'rotate-90' : ''}`}
            aria-hidden="true"
          >
            ▸
          </span>
        </span>
      </button>

      {/* Collapsed: a 2-line preview keeps the list scannable without opening every item. */}
      {!open && entry.summary && (
        <p className="line-clamp-2 px-4 pb-4 text-[13px] leading-relaxed text-zinc-400">
          {entry.summary}
        </p>
      )}

      {/* Open: the item's own documentation — write-up, what the verdict/source mean, result, provenance. */}
      {open && (
        <div
          id={panelId}
          className="flex flex-col gap-4 border-t border-white/[0.06] px-4 pb-4 pt-4"
        >
          {/* What this verdict + source mean — so a reader learns the vocabulary. */}
          <div className="flex flex-col gap-1">
            <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-zinc-600">
              what this means
            </p>
            <p className="text-[13px] leading-relaxed text-zinc-300">
              <span className="text-zinc-100">{KIND_LABEL[entry.kind]}</span> —{' '}
              {KIND_MEANING[entry.kind]}
            </p>
            <p className="text-[12px] leading-relaxed text-zinc-500">
              {SOURCE_MEANING[entry.source]}
            </p>
          </div>

          {/* The write-up. */}
          {entry.summary && (
            <div className="flex flex-col gap-1">
              <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-zinc-600">
                write-up
              </p>
              <p className="whitespace-pre-wrap text-[13px] leading-relaxed text-zinc-300">
                {entry.summary}
              </p>
            </div>
          )}

          {/* The ONLY number path: machine rows render their stamped result; human rows never do. */}
          {isMachine && (
            <div className="flex flex-col gap-1">
              <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-zinc-600">
                result
              </p>
              <CatalogVerdict entry={entry} />
            </div>
          )}

          {/* Provenance a reader can follow up on. */}
          <dl className="grid grid-cols-[max-content_1fr] gap-x-3 gap-y-1 font-mono text-[11px]">
            <dt className="text-zinc-600">tested</dt>
            <dd className="text-zinc-400">{entry.testedOn ?? '—'}</dd>
            {entry.evalWindow && (
              <>
                <dt className="text-zinc-600">eval window</dt>
                <dd className="text-zinc-400">{entry.evalWindow}</dd>
              </>
            )}
            <dt className="text-zinc-600">archetype</dt>
            <dd className="truncate text-zinc-400">{entry.archetype}</dd>
          </dl>

          {entry.memoPath && (
            <div className="flex flex-col gap-1">
              <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-zinc-600">
                source memo
              </p>
              <MemoChip memoPath={entry.memoPath} />
            </div>
          )}
        </div>
      )}
    </li>
  )
}

export default function Library() {
  const { catalog, loading, error } = useCatalog()

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-4 px-5 py-8">
      <div className="flex flex-col gap-2">
        <p className="font-mono text-[11px] leading-relaxed text-zinc-600">
          Team-wide prior research — everything that's been tested, newest first.{' '}
          <span className="text-zinc-500">machine-verified</span> rows carry a real audit stamp;{' '}
          <span className="text-zinc-500">human-audited</span> rows are committed-memo references
          with no number. <span className="text-zinc-500">Click any item to open its full write-up.</span>
        </p>
        {/* Compact verdict legend so a first-time reader can decode the pills without opening a row. */}
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-[10px] text-zinc-600">
          {(['KILL', 'WATCHLIST', 'SURVIVOR', 'RETRACTED'] as const).map((k) => (
            <span key={k} className="inline-flex items-center gap-1.5">
              <KindPill kind={k} />
              <span className="text-zinc-600">
                {k === 'KILL'
                  ? 'tested & rejected'
                  : k === 'WATCHLIST'
                    ? 'promising, unproven'
                    : k === 'SURVIVOR'
                      ? 'validated'
                      : 'withdrawn'}
              </span>
            </span>
          ))}
        </div>
      </div>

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
