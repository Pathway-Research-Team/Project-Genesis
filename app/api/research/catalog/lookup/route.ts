/**
 * Research Desk — catalog lookup by fingerprint (WORKER REUSE CHECK).
 * GET /api/research/catalog/lookup?fingerprint=<fp>   (PUBLIC read; no rd_uid cookie)
 *
 * The worker hits this before running a test: if a known result already exists for this harness
 * fingerprint, it REUSES that catalog entry instead of re-running. Shared team knowledge, so —
 * like /api/research/catalog — this is a public read with no rd_uid cookie.
 *
 * Query: ?fingerprint=<non-empty string>   (the harness fingerprint == auditId for machine rows,
 *        or 'human:<slug>' for a seeded memo).
 * Response: { entry: CatalogEntry | null }   ({ entry: null } when the param is absent or no row
 *           matches — never an error for "not found", which is a normal worker outcome).
 *
 * [backend 2026-06-23] Catalog fingerprint lookup (worker reuse decision).
 * Reason: the worker must cheaply ask "has this exact test already been resolved?" before
 *   spending a run; a miss is a normal answer ({ entry: null }), not an error.
 * Revisit: stable.
 */
import { NextResponse } from 'next/server'
import { researchCatalogRepo } from '@/repositories'

export const dynamic = 'force-dynamic'
export const runtime = 'nodejs'

function json(body: unknown, status = 200) {
  return NextResponse.json(body, { status })
}

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url)
  const fingerprint = searchParams.get('fingerprint')

  // Absent/empty fingerprint -> a clean miss, not an error (mirrors a not-found row).
  if (typeof fingerprint !== 'string' || fingerprint.length === 0) {
    return json({ entry: null })
  }

  const entry = await researchCatalogRepo.getCatalogByFingerprint(fingerprint)
  return json({ entry })
}
