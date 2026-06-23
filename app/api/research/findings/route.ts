import { NextResponse } from 'next/server'
import { cookies } from 'next/headers'
import { researchJobsRepo } from '@/repositories'

export const dynamic = 'force-dynamic'
export const runtime = 'nodejs'

const COOKIE_NAME = 'rd_uid'

function jsonResponse(body: unknown, status = 200) {
  return NextResponse.json(body, { status })
}

/**
 * GET /api/research/findings
 * Per-user thread/findings list. userId comes ONLY from the rd_uid cookie (server-
 * namespaced) — NEVER a query param — so one user can never read another's jobs.
 *
 * Phase 0: every job is INTAKE (no worker exists to stamp verdicts yet), so each row maps
 * to an INTAKE finding with NO number. The KILL/WATCHLIST/SURVIVOR verdict shapes arrive
 * in Phase 1 once the worker writes machine-stamped verdicts to Supabase.
 *
 * Response: { findings: Array<{ kind: 'INTAKE', jobId, question, plan, createdAt }> }
 *           401 if no rd_uid cookie.
 */
export async function GET() {
  const cookieStore = await cookies()
  const userId = cookieStore.get(COOKIE_NAME)?.value
  if (!userId) {
    return jsonResponse({ error: 'No research session — name yourself first' }, 401)
  }

  const jobs = await researchJobsRepo.listJobsByUser(userId)

  const findings = jobs.map((job) => ({
    kind: 'INTAKE' as const,
    jobId: job.id,
    question: job.question,
    plan: job.plan,
    createdAt: job.createdAt.toISOString(),
  }))

  return jsonResponse({ findings })
}
