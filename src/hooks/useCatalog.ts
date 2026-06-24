'use client'

import { useEffect, useState } from 'react'
import type { CatalogEntry } from '@/repositories/researchCatalogRepository'
import { readResponseJson } from '@/lib/researchFetch'

/**
 * useCatalog — fetches the TEAM-WIDE research catalog (the Library) ONCE on mount from
 * GET /api/research/catalog and returns it newest-first (the API already orders by tested_on).
 *
 * This is shared, public knowledge (no rd_uid cookie) — every seat sees the same Library, so the
 * fetch is identity-free. Defensive parse via readResponseJson so a 500/HTML body surfaces a real
 * error instead of an opaque "Unexpected end of JSON input".
 *
 * HONESTY LAW: this hook forwards the server's CatalogEntry rows UNTOUCHED — it constructs no
 * numbers and no audit stamps. Whether an entry's number may render is decided downstream by the
 * stamp guard in <Library> (CatalogVerdict), exactly as <VerdictCard> guards the thread.
 *
 * The `import type { CatalogEntry }` above is erased at compile time, so the repository's prisma
 * singleton is never pulled into the client bundle — only the shape is shared (kept in lockstep
 * with the API contract's source of truth).
 */

export type { CatalogEntry }

interface CatalogResponse {
  catalog: CatalogEntry[]
}

export interface UseCatalogResult {
  catalog: CatalogEntry[]
  loading: boolean
  error: string | null
}

export function useCatalog(): UseCatalogResult {
  const [catalog, setCatalog] = useState<CatalogEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false

    async function load() {
      setLoading(true)
      setError(null)
      try {
        const res = await fetch('/api/research/catalog', { headers: { Accept: 'application/json' } })
        const data = await readResponseJson<CatalogResponse>(res)

        if (!res.ok) {
          throw new Error(data.error || `Could not load the catalog (HTTP ${res.status})`)
        }

        if (!cancelled) {
          // Forward the rows untouched; default to [] if the body lacked the array.
          setCatalog(Array.isArray(data.catalog) ? data.catalog : [])
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Could not load the catalog')
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    void load()

    return () => {
      cancelled = true
    }
  }, [])

  return { catalog, loading, error }
}
