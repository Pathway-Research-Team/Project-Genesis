/**
 * Research Desk — shared research catalog (TEAM-WIDE LIBRARY).
 * GET /api/research/catalog   (PUBLIC read; no rd_uid cookie)
 *
 * The catalog is team-wide tested-research, not per-user threads: it holds 'human_audited'
 * reference rows (seeded from committed memos; NULL stamp) and 'machine' rows (worker-produced;
 * real audit stamp). Unlike /api/research/findings (per-user, cookie-gated), this is shared
 * knowledge — every seat sees the same Library — so it is a public read with no rd_uid cookie.
 *
 * Response: { catalog: CatalogEntry[] }   (newest tested_on first; see repo listCatalog order)
 *
 * [backend 2026-06-23] Shared research-catalog read endpoint (team-wide Library).
 * Reason: the desk browses one shared catalog of what's been tested; it is non-sensitive
 *   tested-research, so it must NOT be gated behind a per-user session cookie.
 * Revisit: stable.
 */
import { NextResponse } from 'next/server'
import { researchCatalogRepo } from '@/repositories'

export const dynamic = 'force-dynamic'
export const runtime = 'nodejs'

function json(body: unknown, status = 200) {
  return NextResponse.json(body, { status })
}

export async function GET() {
  const catalog = await researchCatalogRepo.listCatalog()
  return json({ catalog })
}
