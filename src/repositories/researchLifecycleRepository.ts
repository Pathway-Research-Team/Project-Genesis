/**
 * Research Lifecycle Repository
 * Handles all database operations for the research_progress + research_findings tables
 * (research desk Phase 1 — job lifecycle: streamed progress + machine-stamped verdict).
 *
 * Per docs/OFFICIAL/research_desk/02_ARCHITECTURE.md §3 + 03_FRONTEND_INTEGRATION.md §3
 * (SSE schema) / §2.3 (the Verdict/Claim type):
 *  - research_progress is the append-only progress log the worker writes and Vercel SSE-tails.
 *    The BigInt `id` is MONOTONIC and is the SSE Last-Event-ID: a dropped stream resumes via
 *    "rows for this job after lastSeenId, in order". No quantitative claim ever lives here.
 *  - research_findings is the terminal MACHINE-STAMPED verdict — EXACTLY ONE per job. Its
 *    columns map to the src/types/research.ts resolved Verdict (KILL|WATCHLIST|SURVIVOR) + Claim.
 *
 * THE HONESTY LAW, enforced here in DEPTH (behind the NOT NULL columns in migration 007):
 * upsertFinding throws if `auditVerdict` or `auditStampedAt` is missing, so a number can never be
 * persisted without the machine stamp that proves the WORKER — not the browser — computed it.
 *
 * BOUNDARY CONVERSIONS (so the API/JSON is clean): BigInt progress ids are stringified to `string`
 * (BigInt is not JSON-serializable), and Decimal value/ci are converted to `number` via Number().
 * Callers never see a Prisma Decimal or a BigInt. Supabase is the source of truth; prisma singleton
 * from src/lib/prisma (mirrors predictionsRepository / researchJobsRepository).
 *
 * [database 2026-06-23] New research-desk lifecycle repository (Phase 1, additive only).
 * Reason: SSE needs an ordered/resumable progress log and the honesty law needs a finding whose
 *   number cannot be persisted without a machine audit stamp (defense-in-depth behind NOT NULL).
 * Revisit: when the worker (Phase 3) + the non-bypassable audit gate (Phase 4) write these rows live.
 */

import { prisma } from '@/lib/prisma'

// --- Progress -------------------------------------------------------------------------------

/** SSE lifecycle stages (research_progress.stage). Mirrors 03_FRONTEND_INTEGRATION.md §3. */
export type ResearchStage =
  | 'queued'
  | 'leakage_audit'
  | 'honest_backtest'
  | 'verdict'
  | 'error'
  | 'done'

/** Job status the worker transitions through (research_jobs.status). */
export type ResearchJobStatus = 'QUEUED' | 'RUNNING' | 'DONE' | 'ERROR'

/** Inputs to append one progress row (the worker writes these as it runs). */
export interface AppendProgressInput {
  jobId: string
  stage: ResearchStage
  message?: string | null
}

/**
 * A progress row as returned to callers. `id` is the stringified BigInt (the SSE Last-Event-ID):
 * BigInt is NOT JSON-safe, so it crosses the repo boundary as a decimal string.
 */
export interface ProgressRow {
  id: string // stringified BigInt — the monotonic SSE Last-Event-ID
  stage: ResearchStage
  message: string | null
  createdAt: Date
}

// --- Findings -------------------------------------------------------------------------------

/** The resolved verdict kinds that carry a number (everything except INTAKE). */
export type ResolvedVerdictKind = 'KILL' | 'WATCHLIST' | 'SURVIVOR'

/** The machine audit stamp values. */
export type AuditVerdict = 'leakage_clean' | 'leakage_found'

/**
 * Inputs to upsert the terminal finding for a job. `auditVerdict` and `auditStampedAt` are the
 * machine stamp — REQUIRED (the repo throws if either is missing, behind the NOT NULL columns).
 * `ci` is the optional [low, high] confidence interval.
 */
export interface UpsertFindingInput {
  jobId: string
  kind: ResolvedVerdictKind
  metric: string
  value: number
  ci?: [number, number] | null
  auditVerdict: AuditVerdict
  auditStampedAt: Date | string
  auditId: string
  evalWindow: string
}

/**
 * A persisted finding as returned to callers — the resolved-Verdict shape from
 * src/types/research.ts, with Decimal->number already applied at the boundary.
 */
export interface Finding {
  kind: ResolvedVerdictKind
  jobId: string
  claim: {
    metric: string
    value: number
    ci?: [number, number]
    auditVerdict: AuditVerdict
    auditStampedAt: string // ISO
  }
  auditId: string
  evalWindow: string
}

// --- Per-user findings union (exactly the src/types/research.ts Verdict union) --------------

/** An enqueued, not-yet-tested job (no number). Mirrors the INTAKE arm of Verdict. */
export interface IntakeVerdictRow {
  kind: 'INTAKE'
  jobId: string
  question: string
  plan: string
  createdAt: string // ISO
}

/** A resolved, stamped job. Mirrors the KILL|WATCHLIST|SURVIVOR arm of Verdict. */
export interface ResolvedVerdictRow {
  kind: ResolvedVerdictKind
  jobId: string
  claim: {
    metric: string
    value: number
    ci?: [number, number]
    auditVerdict: AuditVerdict
    auditStampedAt: string // ISO
  }
  auditId: string
  evalWindow: string
}

/** Per-job row in the user's findings list — exactly the src/types/research.ts Verdict union. */
export type UserVerdictRow = IntakeVerdictRow | ResolvedVerdictRow

export class ResearchLifecycleRepository {
  /**
   * Append one progress row for a job (the worker calls this as it runs). Returns the MONOTONIC
   * id (stringified BigInt — the SSE Last-Event-ID), the stage, and createdAt. The (job_id, id)
   * index serves the SSE tail.
   */
  async appendProgress(
    input: AppendProgressInput
  ): Promise<{ id: string; stage: ResearchStage; createdAt: Date }> {
    const row = await prisma.researchProgress.create({
      data: {
        jobId: input.jobId,
        stage: input.stage,
        message: input.message ?? null,
      },
      select: { id: true, stage: true, createdAt: true },
    })
    return {
      id: row.id.toString(), // BigInt -> string (JSON-safe)
      stage: row.stage as ResearchStage,
      createdAt: row.createdAt,
    }
  }

  /**
   * List a job's progress rows in ascending id order (the SSE order). `sinceId` (the
   * Last-Event-ID) resumes after a dropped stream — only rows with id > sinceId are returned;
   * omit/null returns from the start. Stringifies each BigInt id at the boundary.
   */
  async listProgressSince(jobId: string, sinceId?: string | null): Promise<ProgressRow[]> {
    const rows = await prisma.researchProgress.findMany({
      where: {
        jobId,
        // sinceId is the Last-Event-ID; parse to BigInt for the > comparison (null = from start).
        ...(sinceId != null && sinceId !== '' ? { id: { gt: BigInt(sinceId) } } : {}),
      },
      orderBy: { id: 'asc' }, // ascending = SSE delivery order
      select: { id: true, stage: true, message: true, createdAt: true },
    })
    return rows.map((r) => ({
      id: r.id.toString(), // BigInt -> string (JSON-safe)
      stage: r.stage as ResearchStage,
      message: r.message,
      createdAt: r.createdAt,
    }))
  }

  /**
   * Transition a job's status (QUEUED | RUNNING | DONE | ERROR). The worker calls this as it
   * moves through the lifecycle; the @updatedAt column bumps automatically.
   */
  async updateJobStatus(jobId: string, status: ResearchJobStatus): Promise<void> {
    await prisma.researchJob.update({
      where: { id: jobId },
      data: { status },
    })
  }

  /**
   * Upsert the terminal finding for a job (one per job — unique on job_id). DEFENSE IN DEPTH
   * behind the NOT NULL columns: throws if the machine stamp (auditVerdict / auditStampedAt) is
   * missing, so a number can never be persisted without proof the worker computed it. Decimal
   * value/ci are converted to number on the way back out.
   */
  async upsertFinding(input: UpsertFindingInput): Promise<Finding> {
    // THE HONESTY LAW (defense-in-depth): a number cannot exist without the machine stamp.
    if (!input.auditVerdict) {
      throw new Error(
        'upsertFinding: auditVerdict is required (the machine stamp) — refusing to persist an unstamped number.'
      )
    }
    if (!input.auditStampedAt) {
      throw new Error(
        'upsertFinding: auditStampedAt is required (the machine stamp) — refusing to persist an unstamped number.'
      )
    }

    const stampedAt =
      input.auditStampedAt instanceof Date ? input.auditStampedAt : new Date(input.auditStampedAt)
    const ciLow = input.ci ? input.ci[0] : null
    const ciHigh = input.ci ? input.ci[1] : null

    const row = await prisma.researchFinding.upsert({
      where: { jobId: input.jobId }, // one finding per job
      create: {
        jobId: input.jobId,
        kind: input.kind,
        metric: input.metric,
        value: input.value,
        ciLow,
        ciHigh,
        auditVerdict: input.auditVerdict,
        auditStampedAt: stampedAt,
        auditId: input.auditId,
        evalWindow: input.evalWindow,
      },
      update: {
        kind: input.kind,
        metric: input.metric,
        value: input.value,
        ciLow,
        ciHigh,
        auditVerdict: input.auditVerdict,
        auditStampedAt: stampedAt,
        auditId: input.auditId,
        evalWindow: input.evalWindow,
      },
      select: {
        jobId: true,
        kind: true,
        metric: true,
        value: true,
        ciLow: true,
        ciHigh: true,
        auditVerdict: true,
        auditStampedAt: true,
        auditId: true,
        evalWindow: true,
      },
    })

    return this.toFinding(row)
  }

  /**
   * Fetch the terminal finding for a job, or null if the job is unresolved. Decimal->number and
   * Date->ISO conversions applied at the boundary so the JSON is clean.
   */
  async getFinding(jobId: string): Promise<Finding | null> {
    const row = await prisma.researchFinding.findUnique({
      where: { jobId },
      select: {
        jobId: true,
        kind: true,
        metric: true,
        value: true,
        ciLow: true,
        ciHigh: true,
        auditVerdict: true,
        auditStampedAt: true,
        auditId: true,
        evalWindow: true,
      },
    })
    return row ? this.toFinding(row) : null
  }

  /**
   * List a user's jobs newest-first with their verdict, LEFT JOINing research_findings. Each row
   * is EXACTLY the src/types/research.ts Verdict union: an unresolved job returns the INTAKE arm
   * {kind:'INTAKE', jobId, question, plan, createdAt}; a resolved job returns the stamped arm
   * {kind, jobId, claim, auditId, evalWindow}. Server-namespaced: the caller passes the
   * cookie-trusted userId, never a query param. Decimal->number / Date->ISO at the boundary.
   */
  async listFindingsByUser(userId: string): Promise<UserVerdictRow[]> {
    const jobs = await prisma.researchJob.findMany({
      where: { userId },
      orderBy: { createdAt: 'desc' },
      select: {
        id: true,
        question: true,
        plan: true,
        createdAt: true,
        finding: {
          select: {
            kind: true,
            metric: true,
            value: true,
            ciLow: true,
            ciHigh: true,
            auditVerdict: true,
            auditStampedAt: true,
            auditId: true,
            evalWindow: true,
          },
        },
      },
    })

    return jobs.map((job): UserVerdictRow => {
      const f = job.finding
      if (!f) {
        // Unresolved -> INTAKE arm (no number exists). Mirrors Verdict's INTAKE shape; plan
        // defaults to '' when the intake row carried a null plan.
        return {
          kind: 'INTAKE',
          jobId: job.id,
          question: job.question,
          plan: job.plan ?? '',
          createdAt: job.createdAt.toISOString(),
        }
      }
      // Resolved -> stamped arm.
      return {
        kind: f.kind as ResolvedVerdictKind,
        jobId: job.id,
        claim: {
          metric: f.metric,
          value: Number(f.value),
          ...(f.ciLow != null && f.ciHigh != null
            ? { ci: [Number(f.ciLow), Number(f.ciHigh)] as [number, number] }
            : {}),
          auditVerdict: f.auditVerdict as AuditVerdict,
          auditStampedAt: f.auditStampedAt.toISOString(),
        },
        auditId: f.auditId,
        evalWindow: f.evalWindow,
      }
    })
  }

  /** Map a persisted finding row to the boundary-clean Finding shape (Decimal->number, Date->ISO). */
  private toFinding(row: {
    jobId: string
    kind: string
    metric: string
    value: unknown
    ciLow: unknown | null
    ciHigh: unknown | null
    auditVerdict: string
    auditStampedAt: Date
    auditId: string
    evalWindow: string
  }): Finding {
    return {
      kind: row.kind as ResolvedVerdictKind,
      jobId: row.jobId,
      claim: {
        metric: row.metric,
        value: Number(row.value),
        ...(row.ciLow != null && row.ciHigh != null
          ? { ci: [Number(row.ciLow), Number(row.ciHigh)] as [number, number] }
          : {}),
        auditVerdict: row.auditVerdict as AuditVerdict,
        auditStampedAt: row.auditStampedAt.toISOString(),
      },
      auditId: row.auditId,
      evalWindow: row.evalWindow,
    }
  }
}

export const researchLifecycleRepo = new ResearchLifecycleRepository()
