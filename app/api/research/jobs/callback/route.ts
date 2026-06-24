/**
 * Research Desk — worker -> app callback (the WORKER->APP BOUNDARY).
 * POST /api/research/jobs/callback   (CRON_SECRET-guarded; internal)
 *
 * This is the ONLY writer of research_progress + research_findings — the worker's authority.
 * Per 03_FRONTEND_INTEGRATION.md §3: Vercel may only (a) enqueue and (b) render what the worker
 * wrote to Supabase. No browser-reachable route writes progress or a verdict; only the operator
 * worker (Phase 2) holds CRON_SECRET, so the machine stamp (auditVerdict / auditStampedAt) can
 * only originate here. The SSE stream merely TAILS the rows this route appends.
 *
 * Two body shapes:
 *   (a) progress {jobId, stage, message?}  — append a progress row + transition job status.
 *   (b) verdict  {jobId, verdict}          — TERMINAL: persist the machine-stamped finding,
 *                                            append a 'verdict' progress row, mark job DONE.
 *
 * THE HONESTY LAW (defense in depth): the verdict shape is validated SERVER-SIDE here before it
 * is ever persisted — kind must be one of KILL|WATCHLIST|SURVIVOR, claim.metric/value must be
 * present, AND the machine stamp (claim.auditVerdict + claim.auditStampedAt) must be present.
 * The repository enforces the same NOT NULL stamp; this is the second wall.
 *
 * [backend 2026-06-23] Research-desk worker callback (Phase 1): sole writer of progress+verdicts.
 * Reason: progress/verdict rows must enter Supabase ONLY through the CRON_SECRET-guarded boundary,
 *   never via a browser-reachable route, so a stamped number can only originate at the worker.
 * Revisit: when the Phase 2 operator worker holds CRON_SECRET and drives this end-to-end.
 */
import { NextResponse } from 'next/server'
import { researchJobsRepo, researchLifecycleRepo, researchCatalogRepo } from '@/repositories'
import type { ResearchStage } from '@/repositories'

export const dynamic = 'force-dynamic'
export const runtime = 'nodejs'

/** Progress stages the worker may post (the terminal 'verdict' stage is written by THIS route,
 *  not posted by the worker — the worker posts the verdict body instead). */
const PROGRESS_STAGES = new Set<ResearchStage>([
  'queued',
  'leakage_audit',
  'honest_backtest',
  'error',
  'done',
])

const RESOLVED_KINDS = new Set(['KILL', 'WATCHLIST', 'SURVIVOR'])
const AUDIT_VERDICTS = new Set(['leakage_clean', 'leakage_found'])

function json(body: unknown, status = 200) {
  return NextResponse.json(body, { status })
}

/**
 * Cron-auth guard (mirrors app/api/v2/swing/resolve/route.ts:requireCron). FAIL CLOSED: if
 * CRON_SECRET is unset we 401 — never accept an unauthenticated verdict/progress write. The
 * swing variant only enforces when the secret is set; this is a stricter writer (it stamps
 * verdicts) so an absent secret must reject, not wave through.
 */
function requireCron(request: Request): NextResponse | null {
  const secret = process.env.CRON_SECRET
  if (!secret) {
    return json({ error: 'unauthorized: CRON_SECRET unset (fail closed)' }, 401)
  }
  if (request.headers.get('authorization') !== `Bearer ${secret}`) {
    return json({ error: 'unauthorized' }, 401)
  }
  return null
}

export async function POST(request: Request) {
  const denied = requireCron(request)
  if (denied) return denied

  let body: unknown
  try {
    body = await request.json()
  } catch {
    return json({ error: 'invalid JSON body' }, 400)
  }
  if (typeof body !== 'object' || body === null) {
    return json({ error: 'body must be an object' }, 400)
  }

  const b = body as Record<string, unknown>
  const jobId = b.jobId
  if (typeof jobId !== 'string' || jobId.length === 0) {
    return json({ error: 'jobId is required' }, 400)
  }

  // The job must exist (the worker only ever calls back for an enqueued job).
  const job = await researchJobsRepo.getJob(jobId)
  if (!job) {
    return json({ error: 'unknown jobId' }, 404)
  }

  // --- Shape (b): terminal verdict ----------------------------------------------------------
  if ('verdict' in b) {
    const verdict = b.verdict
    if (typeof verdict !== 'object' || verdict === null) {
      return json({ error: 'verdict must be an object' }, 400)
    }
    const v = verdict as Record<string, unknown>
    const kind = v.kind
    const claim = v.claim

    if (typeof kind !== 'string' || !RESOLVED_KINDS.has(kind)) {
      return json({ error: 'verdict.kind must be KILL | WATCHLIST | SURVIVOR' }, 400)
    }
    if (typeof claim !== 'object' || claim === null) {
      return json({ error: 'verdict.claim is required' }, 400)
    }
    const c = claim as Record<string, unknown>

    if (typeof c.metric !== 'string' || c.metric.length === 0) {
      return json({ error: 'verdict.claim.metric is required' }, 400)
    }
    if (typeof c.value !== 'number' || !Number.isFinite(c.value)) {
      return json({ error: 'verdict.claim.value must be a finite number' }, 400)
    }

    // THE HONESTY LAW (defense in depth): a number cannot be persisted without the machine stamp.
    if (typeof c.auditVerdict !== 'string' || !AUDIT_VERDICTS.has(c.auditVerdict)) {
      return json(
        { error: 'verdict.claim.auditVerdict must be leakage_clean | leakage_found (machine stamp)' },
        400
      )
    }
    if (
      (typeof c.auditStampedAt !== 'string' && !(c.auditStampedAt instanceof Date)) ||
      (typeof c.auditStampedAt === 'string' && c.auditStampedAt.length === 0)
    ) {
      return json(
        { error: 'verdict.claim.auditStampedAt is required (machine stamp)' },
        400
      )
    }

    // Optional ci: when present must be a numeric [low, high] pair.
    let ci: [number, number] | undefined
    if (c.ci != null) {
      if (
        !Array.isArray(c.ci) ||
        c.ci.length !== 2 ||
        typeof c.ci[0] !== 'number' ||
        typeof c.ci[1] !== 'number' ||
        !Number.isFinite(c.ci[0]) ||
        !Number.isFinite(c.ci[1])
      ) {
        return json({ error: 'verdict.claim.ci must be a [number, number] pair' }, 400)
      }
      ci = [c.ci[0], c.ci[1]]
    }

    if (typeof v.auditId !== 'string' || v.auditId.length === 0) {
      return json({ error: 'verdict.auditId is required' }, 400)
    }
    if (typeof v.evalWindow !== 'string' || v.evalWindow.length === 0) {
      return json({ error: 'verdict.evalWindow is required' }, 400)
    }

    const finding = await researchLifecycleRepo.upsertFinding({
      jobId,
      kind: kind as 'KILL' | 'WATCHLIST' | 'SURVIVOR',
      metric: c.metric,
      value: c.value,
      ci: ci ?? null,
      auditVerdict: c.auditVerdict as 'leakage_clean' | 'leakage_found',
      auditStampedAt: c.auditStampedAt as string,
      auditId: v.auditId,
      evalWindow: v.evalWindow,
    })

    // Append the terminal 'verdict' progress row (the SSE 'verdict' event fetches the finding),
    // then mark the job DONE. The stream forwards this stamped finding verbatim — it never recomputes.
    const prog = await researchLifecycleRepo.appendProgress({ jobId, stage: 'verdict' })
    await researchLifecycleRepo.updateJobStatus(jobId, 'DONE')

    // --- Derived convenience: auto-add a 'machine' catalog entry so every resolved verdict
    // becomes shared team knowledge (the worker checks the catalog to REUSE known results).
    // The finding + job status above are the SOURCE OF TRUTH; the catalog is derived. A catalog
    // write must NEVER fail the verdict write, so it is wrapped in its own try/catch and only
    // attempted when the worker sent `archetype` (backward compatible with pre-catalog payloads).
    if (typeof v.archetype === 'string' && v.archetype.length > 0) {
      const archetype = v.archetype
      const title =
        typeof v.title === 'string' && v.title.length > 0
          ? v.title
          : `${archetype} — ${kind}`
      const summary = typeof v.summary === 'string' ? v.summary : null
      try {
        await researchCatalogRepo.upsertCatalogEntry({
          fingerprint: v.auditId, // the harness fingerprint == auditId
          source: 'machine',
          archetype,
          title,
          kind: kind as 'KILL' | 'WATCHLIST' | 'SURVIVOR',
          metric: c.metric,
          value: c.value,
          ci: ci ?? null,
          auditVerdict: c.auditVerdict as 'leakage_clean' | 'leakage_found',
          auditStampedAt: c.auditStampedAt as string,
          evalWindow: v.evalWindow,
          summary,
        })
      } catch (err) {
        // Derived convenience only — the verdict is already durably written. Log and move on.
        console.error(
          `[research/callback] catalog upsert failed for auditId=${String(
            v.auditId
          )} (verdict write already committed):`,
          err
        )
      }
    }

    return json({ ok: true, progressId: prog.id, findingJobId: finding.jobId })
  }

  // --- Shape (a): progress ------------------------------------------------------------------
  const stage = b.stage
  if (typeof stage !== 'string' || !PROGRESS_STAGES.has(stage as ResearchStage)) {
    return json(
      { error: 'stage must be queued | leakage_audit | honest_backtest | error | done' },
      400
    )
  }
  const message =
    typeof b.message === 'string' ? b.message : b.message == null ? null : String(b.message)

  const prog = await researchLifecycleRepo.appendProgress({
    jobId,
    stage: stage as ResearchStage,
    message,
  })

  // Status mapping per the spec: working stages -> RUNNING; error -> ERROR; done -> DONE.
  // 'queued' is the initial enqueue state and does not transition the job here.
  if (stage === 'leakage_audit' || stage === 'honest_backtest') {
    await researchLifecycleRepo.updateJobStatus(jobId, 'RUNNING')
  } else if (stage === 'error') {
    await researchLifecycleRepo.updateJobStatus(jobId, 'ERROR')
  } else if (stage === 'done') {
    await researchLifecycleRepo.updateJobStatus(jobId, 'DONE')
  }

  return json({ ok: true, progressId: prog.id })
}
