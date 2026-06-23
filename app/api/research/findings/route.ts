import { NextResponse } from 'next/server'
import { cookies } from 'next/headers'
import { researchLifecycleRepo } from '@/repositories'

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
 * Phase 1: listFindingsByUser returns EXACTLY the src/types/research.ts Verdict union per job —
 * an unresolved job is the INTAKE arm (no number), a resolved job is the stamped
 * KILL|WATCHLIST|SURVIVOR arm (machine-stamped Claim). The number can only appear here because
 * the worker wrote it through the CRON_SECRET-guarded callback; no number is fabricated.
 *
 * Response: { findings: Verdict[] }   (INTAKE | KILL | WATCHLIST | SURVIVOR)
 *           401 if no rd_uid cookie.
 */
export async function GET() {
  const cookieStore = await cookies()
  const userId = cookieStore.get(COOKIE_NAME)?.value
  if (!userId) {
    return jsonResponse({ error: 'No research session — name yourself first' }, 401)
  }

  const findings = await researchLifecycleRepo.listFindingsByUser(userId)

  return jsonResponse({ findings })
}
