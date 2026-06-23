import { cookies } from 'next/headers'
import { researchUsersRepo, researchLifecycleRepo } from '@/repositories'
import Onboarding from '../components/research/Onboarding'
import ResearchApp from '../components/research/ResearchApp'
import type { RailEntry } from '../components/research/ResearchRail'

export const dynamic = 'force-dynamic'

/**
 * Research Desk — server shell (Phase 0, intake-only).
 *
 * COOKIE-BASED ONBOARDING-VS-APP DECISION (per 03_FRONTEND_INTEGRATION.md §2.1, §4.1):
 *   1. Read the HttpOnly `rd_uid` cookie via next/headers cookies() — server-only; the browser
 *      can never read it. This cookie is the server-trusted principal.
 *   2. No cookie, or an unknown/expired id (getUser -> null)  => render <Onboarding/>.
 *   3. Valid id => render <ResearchApp/>, seeded server-side with this user's findings for a fast,
 *      per-user first paint. Findings are namespaced by the cookie id, never a query param, so one
 *      user can never see another's.
 *
 * HONESTY LAW: listFindingsByUser returns the src/types/research.ts Verdict union (INTAKE for an
 * unresolved job, the stamped KILL/WATCHLIST/SURVIVOR arm for a resolved one). The rail is seeded
 * with ONLY each row's `kind` — a number is never lifted into the rail or thread here. The single
 * number-render path remains <VerdictCard>, which independently re-checks the machine stamp.
 */
export default async function Home() {
  const cookieStore = await cookies()
  const userId = cookieStore.get('rd_uid')?.value

  if (!userId) {
    return <Onboarding />
  }

  const user = await researchUsersRepo.getUser(userId)
  if (!user) {
    // Stale/forged cookie (e.g. after a DB reset) — treat as unauthenticated.
    return <Onboarding />
  }

  // Bump the rolling session and load this user's prior threads (newest-first) for first paint.
  // listFindingsByUser LEFT-JOINs research_findings, so a resolved job surfaces its real verdict
  // KIND (KILL/WATCHLIST/SURVIVOR) at first paint; an unresolved job surfaces as INTAKE.
  await researchUsersRepo.touchLastSeen(userId)
  const findings = await researchLifecycleRepo.listFindingsByUser(userId)

  // The rail shows only the verdict KIND, never a number — we read just `kind` (+ question/date)
  // off the union row. The INTAKE arm carries `question`; the resolved arm does not, so we fall
  // back to '' there (the rail row keys off jobId + kind regardless).
  const initialFindings: RailEntry[] = findings.map((row) => ({
    jobId: row.jobId,
    question: row.kind === 'INTAKE' ? row.question : '',
    kind: row.kind,
    createdAt: row.kind === 'INTAKE' ? row.createdAt : row.claim.auditStampedAt,
  }))

  return <ResearchApp displayName={user.displayName} initialFindings={initialFindings} />
}
