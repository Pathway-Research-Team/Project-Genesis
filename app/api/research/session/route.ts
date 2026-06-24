import { NextResponse } from 'next/server'
import { researchUsersRepo } from '@/repositories'

export const dynamic = 'force-dynamic'
export const runtime = 'nodejs'

// Display-name cap. The name is cosmetic (non-unique, editable); the cookie-bound
// userId is the real principal that namespaces every job/finding.
const MAX_NAME_CHARS = 80

// rd_uid cookie: 30-day rolling identity. Phase 0 stores the RAW UUID — HttpOnly
// already blocks JS reads and UUIDv4s are not enumerable, so a raw id is safe enough
// for intake-only (no compute behind it to abuse). P1: HMAC-sign the id with a server
// secret so a stolen/forged cookie can't impersonate a principal before the worker lands.
const COOKIE_NAME = 'rd_uid'
const COOKIE_MAX_AGE_SECONDS = 60 * 60 * 24 * 30 // 30 days

function jsonResponse(body: unknown, status = 200) {
  return NextResponse.json(body, { status })
}

/**
 * POST /api/research/session
 * Onboarding "what should we call you?" -> mint a server-trusted research user.
 *
 * Request:  { displayName: string }
 * Response: { userId: string, displayName: string }  (sets HttpOnly rd_uid cookie)
 *           400 on empty/over-long name.
 */
export async function POST(request: Request) {
  let body: unknown
  try {
    body = await request.json()
  } catch {
    return jsonResponse({ error: 'Invalid JSON body' }, 400)
  }

  const rawName = (body as { displayName?: unknown })?.displayName
  if (typeof rawName !== 'string') {
    return jsonResponse({ error: 'displayName is required' }, 400)
  }

  const displayName = rawName.trim()
  if (!displayName) {
    return jsonResponse({ error: 'displayName must not be empty' }, 400)
  }
  if (displayName.length > MAX_NAME_CHARS) {
    return jsonResponse({ error: `displayName must be <= ${MAX_NAME_CHARS} characters` }, 400)
  }

  let user: { id: string; displayName: string }
  try {
    user = await researchUsersRepo.upsertUser({ displayName })
  } catch (err) {
    // Most common cause: DATABASE_URL not loaded (Next does not read .env.vercel.local) or the
    // 006/007 migrations not applied. Return JSON so the client shows a real message instead of
    // the opaque "Unexpected end of JSON input".
    console.error('[research/session] upsertUser failed:', err)
    return jsonResponse(
      { error: 'Research session store is unavailable (check DATABASE_URL + migrations).' },
      503,
    )
  }

  const response = jsonResponse({ userId: user.id, displayName: user.displayName })
  response.cookies.set({
    name: COOKIE_NAME,
    value: user.id,
    httpOnly: true,
    // Secure only in production: a Secure cookie is dropped over http://localhost in some
    // browsers, which would loop onboarding. Localhost dev is http; prod is https.
    secure: process.env.NODE_ENV === 'production',
    sameSite: 'lax',
    path: '/',
    maxAge: COOKIE_MAX_AGE_SECONDS,
  })
  return response
}
