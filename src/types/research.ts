/**
 * Research Desk — the verdict type system.
 *
 * This file encodes the honesty law at the type level (per 03_FRONTEND_INTEGRATION.md §2.3):
 * a quantitative `Claim` and its machine audit stamp are the SAME object, so a number can
 * never exist in the type system without the stamp that proves the worker — not the browser —
 * computed it.
 *
 * `INTAKE` deliberately has NO `claim` field. Attaching a number to an unaudited finding is
 * therefore a compile-time type error, not a runtime convention.
 *
 * Phase 0 only ever constructs/renders the `INTAKE` arm. The KILL/WATCHLIST/SURVIVOR arms are
 * defined now so Phase 1 (streaming + worker-stamped verdicts) just lights them up — no
 * restructuring of the type or the single render path through <VerdictCard>.
 */

/**
 * A stamped quantitative claim. The `value` (the number) is ONLY reachable through this object,
 * and this object only ever appears inside a non-INTAKE verdict. The two audit fields are written
 * exclusively by the worker via the CRON_SECRET-guarded callback — never by any browser-reachable
 * code — which is what makes the stamp trustworthy.
 */
export type Claim = {
  /** e.g. "net win rate", "expectancy/trade" */
  metric: string
  /** the number — only reachable via a stamped verdict */
  value: number
  /** confidence interval, when available */
  ci?: [number, number]
  /** machine stamp, REQUIRED — proves a leakage audit ran */
  auditVerdict: 'leakage_clean' | 'leakage_found'
  /** ISO timestamp — proves the WORKER, not the browser, computed the number */
  auditStampedAt: string
}

/**
 * The discriminated union the whole UI keys off `kind`.
 *
 * - INTAKE: an enqueued, not-yet-tested question. Carries the research `plan` (text is allowed),
 *   and explicitly NO `claim` / number.
 * - KILL | WATCHLIST | SURVIVOR: a resolved verdict. Always carries a stamped `Claim`, the
 *   originating `auditId`, and the honest evaluation window.
 */
export type Verdict =
  | {
      kind: 'INTAKE'
      jobId: string
      question: string
      plan: string
      createdAt: string
    }
  | {
      kind: 'KILL' | 'WATCHLIST' | 'SURVIVOR'
      jobId: string
      claim: Claim
      auditId: string
      evalWindow: string
    }

/** Convenience: the verdict kinds that carry a number (everything except INTAKE). */
export type ResolvedVerdictKind = Exclude<Verdict['kind'], 'INTAKE'>
