import { NextResponse } from 'next/server'
import { cookies } from 'next/headers'
import { researchJobsRepo } from '@/repositories'

export const dynamic = 'force-dynamic'
export const runtime = 'nodejs'

const MAX_PROMPT_CHARS = 12_000
const COOKIE_NAME = 'rd_uid'

// STATIC intake plan. Phase 0 is ENQUEUE-ONLY: no LLM, no backtest, no number ever
// returned. This template only describes how the question WILL be tested once a worker
// is live. It MUST contain no numbers and no verdict — the type law (INTAKE has no
// `claim` field) makes attaching a number to an unaudited finding unrepresentable.
const INTAKE_PLAN =
  'Queued for the research desk. When a worker is live this will run: ' +
  'inventor framing -> edge-prosecutor falsification battery -> honest day-block backtest -> ' +
  'machine-stamped verdict. NOT YET TESTED.'

function jsonResponse(body: unknown, status = 200) {
  return NextResponse.json(body, { status })
}

/**
 * reCAPTCHA verification — DEFERRED for Phase 0 (intake-only, no compute to abuse).
 *
 * NON-FATAL when unconfigured: if RECAPTCHA_SECRET_KEY is missing we log a one-line
 * warning and proceed (we do NOT throw, even in production) because a QUEUED intake row
 * carries no LLM/backtest cost. If BOTH a secret and a token are present we still verify
 * and reject on failure.
 *
 * P1-2: must fail-closed + rate-limit before exposing the worker (Phase 1).
 */
async function verifyRecaptcha(token: unknown) {
  const secret = process.env.RECAPTCHA_SECRET_KEY

  if (!secret) {
    console.warn('[research/chat] RECAPTCHA_SECRET_KEY unset — skipping verification (Phase 0 intake-only).')
    return
  }

  // Secret is configured but no usable token was sent: nothing to verify, proceed.
  if (typeof token !== 'string' || token.length < 10) {
    console.warn('[research/chat] reCAPTCHA secret set but no token provided — proceeding (Phase 0 intake-only).')
    return
  }

  const response = await fetch('https://www.google.com/recaptcha/api/siteverify', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({
      secret,
      response: token,
    }),
  })
  const result = await response.json()

  if (!result.success) {
    throw new Error('reCAPTCHA verification failed')
  }
}

/**
 * POST /api/research/chat  (ENQUEUE-ONLY — the facade is gone)
 * Identity comes from the rd_uid cookie; the question is enqueued as a durable intake job.
 * No LLM call, no filesystem write, no number.
 *
 * Request:  { question: string }  (userId from rd_uid cookie)
 * Response: { jobId: string, status: 'INTAKE', plan: string }
 *           401 if no rd_uid cookie ("name yourself first"); 400 on empty/over-long question.
 */
export async function POST(request: Request) {
  try {
    const cookieStore = await cookies()
    const userId = cookieStore.get(COOKIE_NAME)?.value
    if (!userId) {
      return jsonResponse({ error: 'No research session — name yourself first' }, 401)
    }

    let body: unknown
    try {
      body = await request.json()
    } catch {
      return jsonResponse({ error: 'Invalid JSON body' }, 400)
    }

    await verifyRecaptcha((body as { recaptchaToken?: unknown })?.recaptchaToken)

    const rawQuestion = (body as { question?: unknown })?.question
    const question =
      typeof rawQuestion === 'string' ? rawQuestion.slice(0, MAX_PROMPT_CHARS).trim() : ''
    if (!question) {
      return jsonResponse({ error: 'question is required' }, 400)
    }

    const job = await researchJobsRepo.createJob({ userId, question, plan: INTAKE_PLAN })

    return jsonResponse({ jobId: job.id, status: 'INTAKE', plan: INTAKE_PLAN })
  } catch (error) {
    return jsonResponse(
      { error: error instanceof Error ? error.message : 'Research intake failed' },
      500
    )
  }
}
