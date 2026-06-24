/**
 * Research Catalog Repository
 * Handles all database operations for the research_catalog table — the team-wide, strategy-level
 * store of "what's been tested" that (a) the desk browses in the UI Library and (b) the worker
 * checks to REUSE a known result instead of re-running a test.
 *
 * Per supabase/migrations/008_research_catalog.sql + the ResearchCatalog model in
 * prisma/schema.prisma. The catalog holds TWO kinds of entries, split by `source`, and the
 * HONESTY LAW governs the split — enforced HERE, in code, because both shapes are legal rows in
 * this one table (so it cannot be a NOT NULL column the way research_findings does it):
 *
 *   source='machine'        — produced by the worker; carries the REAL audit stamp. upsert THROWS
 *                             if auditVerdict or auditStampedAt is missing (mirrors the lifecycle
 *                             repo's stamp guard) — a machine number can never be persisted
 *                             without proof the WORKER, not the browser, computed it.
 *   source='human_audited'  — seeded from the operator's committed memos. REFERENCE KNOWLEDGE,
 *                             never a machine verdict: upsert FORCES auditVerdict /
 *                             auditStampedAt to NULL, so a human memo can never wear a machine
 *                             stamp.
 *
 * BOUNDARY CONVERSIONS (so the API/JSON is clean): Decimal value/ci -> number via Number();
 * Date -> ISO string; the DATE tested_on -> 'YYYY-MM-DD'. Callers never see a Prisma Decimal or a
 * Date. Supabase is the source of truth; prisma singleton from src/lib/prisma (mirrors
 * researchLifecycleRepository / predictionsRepository).
 *
 * [database 2026-06-23] New shared research-catalog repository (team-wide, additive only).
 * Reason: the desk needs a browsable strategy-level catalog AND the worker needs to reuse known
 *   results; human memos must be reference-only (NULL stamp), machine rows must carry the stamp.
 * Revisit: when the worker writes 'machine' rows on every resolved harness fingerprint.
 */

import { prisma } from '@/lib/prisma'

/** The verdict kinds a catalog entry can carry. RETRACTED is catalog-only (a withdrawn result). */
export type CatalogKind = 'KILL' | 'WATCHLIST' | 'SURVIVOR' | 'RETRACTED'

/** The two kinds of catalog entry. Drives the honesty split (machine stamp vs reference-only). */
export type CatalogSource = 'machine' | 'human_audited'

/** The machine audit stamp values (machine entries only). */
export type CatalogAuditVerdict = 'leakage_clean' | 'leakage_found'

/**
 * Inputs to upsert one catalog entry (upsert target = fingerprint). The honesty split is on
 * `source`:
 *   - 'machine'       REQUIRES auditVerdict + auditStampedAt (the repo throws if either is
 *                     missing). archetype is the harness archetype key.
 *   - 'human_audited' MUST NOT carry a stamp (the repo forces both NULL). archetype is the literal
 *                     'human_audited'; memoPath points at the committed memo.
 * value/ci/metric/evalWindow/summary/testedOn are optional (machine has the number; a human memo
 * may not).
 */
export interface CatalogUpsertInput {
  fingerprint: string // machine: harness fingerprint (== auditId); human: 'human:<slug>'
  source: CatalogSource
  archetype: string // machine: archetype key; human: 'human_audited'
  title: string
  kind: CatalogKind
  metric?: string | null
  value?: number | null
  ci?: [number, number] | null
  auditVerdict?: CatalogAuditVerdict | null // machine only — REQUIRED when source='machine'
  auditStampedAt?: Date | string | null // machine only — REQUIRED when source='machine'
  evalWindow?: string | null
  summary?: string | null
  memoPath?: string | null
  testedOn?: Date | string | null // DATE — ISO 'YYYY-MM-DD' string or Date
}

/**
 * A catalog entry as returned to callers — boundary-clean (Decimal->number, Date->ISO,
 * DATE->'YYYY-MM-DD'). For a 'human_audited' entry, value/ci/auditVerdict/auditStampedAt are
 * null and the UI renders it distinctly from a machine-stamped result.
 */
export interface CatalogEntry {
  id: string
  fingerprint: string
  source: CatalogSource
  archetype: string
  title: string
  kind: CatalogKind
  metric: string | null
  value: number | null
  ci: [number, number] | null
  auditVerdict: CatalogAuditVerdict | null
  auditStampedAt: string | null // ISO, machine only
  evalWindow: string | null
  summary: string | null
  memoPath: string | null
  testedOn: string | null // 'YYYY-MM-DD', or null
  createdAt: string // ISO
  updatedAt: string // ISO
}

/** Coerce a Date|string|null DATE input to a JS Date at UTC midnight, or null. */
function toDateOrNull(d: Date | string | null | undefined): Date | null {
  if (d == null) return null
  if (d instanceof Date) return d
  // Bare 'YYYY-MM-DD' -> anchor at UTC midnight so the stored DATE is exactly that calendar day.
  return /^\d{4}-\d{2}-\d{2}$/.test(d) ? new Date(`${d}T00:00:00.000Z`) : new Date(d)
}

/** Format a stored DATE as 'YYYY-MM-DD' (UTC), or null. */
function toDateString(d: Date | null): string | null {
  return d ? d.toISOString().slice(0, 10) : null
}

export class ResearchCatalogRepository {
  /**
   * Upsert one catalog entry (unique on fingerprint). THE HONESTY LAW, enforced in code because
   * both entry shapes are legal rows in this table:
   *   - source='machine'       -> auditVerdict AND auditStampedAt are REQUIRED; throws if either is
   *                               missing (mirrors researchLifecycleRepository.upsertFinding).
   *   - source='human_audited' -> the stamp is FORCED to NULL (a human memo is never a machine
   *                               verdict), even if the caller passed one.
   * Decimal/Date conversions applied on the way back out.
   */
  async upsertCatalogEntry(input: CatalogUpsertInput): Promise<CatalogEntry> {
    // --- Honesty split -----------------------------------------------------------------------
    let auditVerdict: CatalogAuditVerdict | null
    let auditStampedAt: Date | null

    if (input.source === 'machine') {
      // A machine number cannot exist without the machine stamp.
      if (!input.auditVerdict) {
        throw new Error(
          "upsertCatalogEntry: source='machine' requires auditVerdict (the machine stamp) — refusing to persist an unstamped machine result."
        )
      }
      if (!input.auditStampedAt) {
        throw new Error(
          "upsertCatalogEntry: source='machine' requires auditStampedAt (the machine stamp) — refusing to persist an unstamped machine result."
        )
      }
      auditVerdict = input.auditVerdict
      auditStampedAt =
        input.auditStampedAt instanceof Date
          ? input.auditStampedAt
          : new Date(input.auditStampedAt)
    } else if (input.source === 'human_audited') {
      // A human memo is reference knowledge, NEVER a machine verdict — force the stamp NULL.
      auditVerdict = null
      auditStampedAt = null
    } else {
      throw new Error(
        `upsertCatalogEntry: unknown source '${String(
          (input as { source: string }).source
        )}' — expected 'machine' | 'human_audited'.`
      )
    }

    const ciLow = input.ci ? input.ci[0] : null
    const ciHigh = input.ci ? input.ci[1] : null
    const testedOn = toDateOrNull(input.testedOn)

    const data = {
      source: input.source,
      archetype: input.archetype,
      title: input.title,
      kind: input.kind,
      metric: input.metric ?? null,
      value: input.value ?? null,
      ciLow,
      ciHigh,
      auditVerdict,
      auditStampedAt,
      evalWindow: input.evalWindow ?? null,
      summary: input.summary ?? null,
      memoPath: input.memoPath ?? null,
      testedOn,
    }

    const row = await prisma.researchCatalog.upsert({
      where: { fingerprint: input.fingerprint },
      create: { fingerprint: input.fingerprint, ...data },
      update: data,
    })

    return this.toEntry(row)
  }

  /** Fetch a single catalog entry by fingerprint, or null. Boundary-clean. */
  async getCatalogByFingerprint(fingerprint: string): Promise<CatalogEntry | null> {
    const row = await prisma.researchCatalog.findUnique({ where: { fingerprint } })
    return row ? this.toEntry(row) : null
  }

  /**
   * List the whole catalog newest-first by tested_on (the Library order). Rows with a NULL
   * tested_on sort last. Decimal->number, Date->ISO, DATE->'YYYY-MM-DD' applied at the boundary.
   */
  async listCatalog(): Promise<CatalogEntry[]> {
    const rows = await prisma.researchCatalog.findMany({
      orderBy: [{ testedOn: { sort: 'desc', nulls: 'last' } }, { createdAt: 'desc' }],
    })
    return rows.map((r) => this.toEntry(r))
  }

  /** Map a persisted row to the boundary-clean CatalogEntry (Decimal->number, Date->ISO, DATE->str). */
  private toEntry(row: {
    id: string
    fingerprint: string
    source: string
    archetype: string
    title: string
    kind: string
    metric: string | null
    value: unknown | null
    ciLow: unknown | null
    ciHigh: unknown | null
    auditVerdict: string | null
    auditStampedAt: Date | null
    evalWindow: string | null
    summary: string | null
    memoPath: string | null
    testedOn: Date | null
    createdAt: Date
    updatedAt: Date
  }): CatalogEntry {
    return {
      id: row.id,
      fingerprint: row.fingerprint,
      source: row.source as CatalogSource,
      archetype: row.archetype,
      title: row.title,
      kind: row.kind as CatalogKind,
      metric: row.metric,
      value: row.value != null ? Number(row.value) : null,
      ci:
        row.ciLow != null && row.ciHigh != null
          ? [Number(row.ciLow), Number(row.ciHigh)]
          : null,
      auditVerdict: (row.auditVerdict as CatalogAuditVerdict | null) ?? null,
      auditStampedAt: row.auditStampedAt ? row.auditStampedAt.toISOString() : null,
      evalWindow: row.evalWindow,
      summary: row.summary,
      memoPath: row.memoPath,
      testedOn: toDateString(row.testedOn),
      createdAt: row.createdAt.toISOString(),
      updatedAt: row.updatedAt.toISOString(),
    }
  }
}

export const researchCatalogRepo = new ResearchCatalogRepository()
