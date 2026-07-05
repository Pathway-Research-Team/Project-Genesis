import { NextResponse } from 'next/server'
import { cookies } from 'next/headers'
import { researchJobsRepo } from '@/repositories'
import { generateIntakeFraming } from '@/lib/researchIntake'

export const dynamic = 'force-dynamic'
export const runtime = 'nodejs'

const MAX_PROMPT_CHARS = 12_000
const COOKIE_NAME = 'rd_uid'

// STATIC fallback plan, used only if the intake-framing LLM call fails (missing key, provider
// outage) so the question is still enqueued and never lost. The live path generates a tailored
// plan via generateIntakeFraming(). Like that call, this text describes how the question WILL be
// tested — no backtest, no number, no verdict. The type law (INTAKE has no `claim` field) makes
// attaching a number to an unaudited finding unrepresentable; this endpoint never emits one.
const FALLBACK_INTAKE_PLAN =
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
 * POST /api/research/chat  (ENQUEUE + honest framing)
 * Identity comes from the rd_uid cookie; the question is enqueued as a durable intake job.
 * ONE honest LLM call frames HOW the desk would test the question (no number, no verdict — see
 * src/lib/researchIntake.ts); no filesystem write; the machine-stamped verdict still comes only
 * from the operator worker.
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

    // Honest intake framing: Claude describes HOW the desk would test this question — never a
    // verdict or a number. Fail OPEN: if the LLM call errors (missing key, provider outage),
    // fall back to the static template so the question is still enqueued and never lost.
    let plan = FALLBACK_INTAKE_PLAN
    try {
      plan = await generateIntakeFraming(question)
    } catch (error) {
      console.warn(
        '[research/chat] intake framing LLM call failed — using static fallback plan:',
        error instanceof Error ? error.message : error
      )
    }

    const job = await researchJobsRepo.createJob({ userId, question, plan })

    return jsonResponse({ jobId: job.id, status: 'INTAKE', plan })
  } catch (error) {
    return jsonResponse(
      { error: error instanceof Error ? error.message : 'Research intake failed' },
      500
    )
  }
}
