import { cookies } from 'next/headers'
import { researchUsersRepo, researchJobsRepo } from '@/repositories'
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
 * HONESTY LAW: Phase 0 produces no numbers. listJobsByUser returns QUEUED intake rows only, which
 * map to INTAKE rail entries (kind only — never a claim). The single number-render path is
 * <VerdictCard>, exercised nowhere in Phase 0.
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
  await researchUsersRepo.touchLastSeen(userId)
  const jobs = await researchJobsRepo.listJobsByUser(userId)

  // Phase 0: every job is an enqueued INTAKE. The rail shows only the verdict KIND, never a number.
  const initialFindings: RailEntry[] = jobs.map((job) => ({
    jobId: job.id,
    question: job.question,
    kind: 'INTAKE',
    createdAt: job.createdAt.toISOString(),
  }))

  return <ResearchApp displayName={user.displayName} initialFindings={initialFindings} />
}
