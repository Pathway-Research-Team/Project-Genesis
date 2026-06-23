import type { Verdict } from '@/types/research'

/**
 * VerdictCard — the ONLY component in the entire UI permitted to render a quantitative claim.
 *
 * ============================ THE HONESTY LAW, MADE PHYSICAL ============================
 *
 * There is exactly ONE code path from "a number" to "the screen," and it runs through the
 * stamp guard below. A number is NEVER lifted out of this component into thread text, rail
 * pills, or tooltips. Enforced by three layers:
 *
 *   1. TYPE LEVEL (src/types/research.ts): `INTAKE` has no `claim` field, so "number without
 *      verdict" is unrepresentable. `Claim.value` only exists alongside a REQUIRED machine
 *      stamp (`auditVerdict` + `auditStampedAt`).
 *
 *   2. RENDER-TIME GUARD (this file, defense in depth): even if a malformed object slips past
 *      the type system at runtime (bad JSON from the network, a future refactor), a non-INTAKE
 *      verdict whose stamp is missing renders a HARD ERROR STATE instead of the number. A
 *      number without a machine stamp literally fails to render.
 *
 *   3. SINGLE RENDER PATH: nothing else in the app reads `claim.value`. Grep for `.value` and
 *      `Claim` — they appear only here.
 *
 * Phase 0 only ever exercises the INTAKE arm (no worker exists yet, so no `claim` is ever
 * produced). The resolved arms + their guard are wired now so Phase 1 just lights them up.
 *
 * GUARD ASSERTIONS (unit-style, documented for the test that lands in Phase 1):
 *   - INTAKE input            -> renders the "NOT YET TESTED" card, no percentage, no number.
 *   - SURVIVOR + valid stamp  -> renders number fused to verdict pill + eval window (Phase 1).
 *   - SURVIVOR + missing stamp -> renders the hard error state, NEVER the number.
 * =======================================================================================
 */

const VERDICT_LABEL: Record<Exclude<Verdict['kind'], 'INTAKE'>, string> = {
  KILL: 'KILL',
  WATCHLIST: 'WATCHLIST',
  SURVIVOR: 'SURVIVOR',
}

// Color is the ONLY place color carries meaning on the research surface.
const VERDICT_ACCENT: Record<Exclude<Verdict['kind'], 'INTAKE'>, string> = {
  KILL: 'text-rose-300 border-rose-300/30',
  WATCHLIST: 'text-amber-300 border-amber-300/30',
  SURVIVOR: 'text-emerald-300 border-emerald-300/30',
}

function formatTimestamp(iso: string): string {
  // Monospace, no locale surprises: keep the ISO date for ids/dates per the terminal aesthetic.
  return iso.slice(0, 10)
}

export default function VerdictCard({ verdict }: { verdict: Verdict }) {
  // ---- INTAKE arm: the only arm Phase 0 ever renders. NO number, by construction. ----
  if (verdict.kind === 'INTAKE') {
    return (
      <article className="rounded-lg border border-white/10 bg-white/[0.02] p-4">
        <div className="flex items-center justify-between gap-3">
          <span className="inline-flex items-center rounded border border-white/15 px-2 py-0.5 font-mono text-[11px] uppercase tracking-[0.18em] text-zinc-400">
            Not yet tested
          </span>
          <span className="font-mono text-[11px] text-zinc-600">
            {verdict.jobId.slice(0, 8)} · {formatTimestamp(verdict.createdAt)}
          </span>
        </div>
        <p className="mt-3 whitespace-pre-wrap text-sm leading-relaxed text-zinc-300">
          {verdict.plan}
        </p>
      </article>
    )
  }

  // ---- RENDER-TIME STAMP GUARD (defense in depth) ----
  // A resolved verdict MUST carry a machine stamp. If the stamp is absent, render a hard error
  // state — the number is withheld. This is the honesty law's last line of defense at runtime.
  const claim = verdict.claim
  const stampMissing =
    !claim ||
    (claim.auditVerdict !== 'leakage_clean' && claim.auditVerdict !== 'leakage_found') ||
    !claim.auditStampedAt

  if (stampMissing) {
    return (
      <article className="rounded-lg border border-rose-400/40 bg-rose-500/[0.06] p-4">
        <span className="inline-flex items-center rounded border border-rose-400/40 px-2 py-0.5 font-mono text-[11px] uppercase tracking-[0.18em] text-rose-300">
          Unstamped verdict — withheld
        </span>
        <p className="mt-3 text-sm leading-relaxed text-rose-200/80">
          A quantitative claim arrived without a machine audit stamp. The number is not rendered.
        </p>
      </article>
    )
  }

  // ---- Resolved arm (Phase 1): number FUSED to the verdict pill + eval window + stamp. ----
  // Renders ONE line per §2.3, e.g.:
  //   SURVIVOR · net win 74% · CI [61,84] · leakage-clean · eval 2021-01→2025-12 · audit #a3f1
  // The number is fused to its verdict pill here and NOWHERE else — this is the sole number path.
  const accent = VERDICT_ACCENT[verdict.kind]
  const label = VERDICT_LABEL[verdict.kind]
  const ci = claim.ci ? ` · CI [${claim.ci[0]},${claim.ci[1]}]` : ''

  return (
    <article className={`rounded-lg border bg-white/[0.02] p-4 ${accent}`}>
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 font-mono text-sm">
        <span className="font-semibold uppercase tracking-[0.12em]">{label}</span>
        <span className="text-zinc-500">·</span>
        <span className="text-zinc-200">
          {claim.metric} {claim.value}
          {ci}
        </span>
        <span className="text-zinc-500">·</span>
        <span className="text-zinc-400">
          {claim.auditVerdict === 'leakage_clean' ? 'leakage-clean' : 'leakage-found'}
        </span>
        <span className="text-zinc-500">·</span>
        <span className="text-zinc-400">eval {verdict.evalWindow}</span>
        <span className="text-zinc-500">·</span>
        <span className="text-zinc-600">audit #{verdict.auditId.slice(0, 4)}</span>
      </div>
      <p className="mt-2 font-mono text-[11px] text-zinc-600">
        stamped {formatTimestamp(claim.auditStampedAt)}
      </p>
    </article>
  )
}
