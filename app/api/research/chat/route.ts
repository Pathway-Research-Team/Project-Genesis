import { generateText } from 'ai'
import { mkdir, readFile, writeFile } from 'fs/promises'
import path from 'path'
import { NextResponse } from 'next/server'

export const dynamic = 'force-dynamic'
export const runtime = 'nodejs'

const LAB_ROOT = path.resolve('research-lab')
const MAX_PROMPT_CHARS = 12_000
const RESEARCH_MODEL = process.env.RESEARCH_TEAM_MODEL || 'openai/gpt-5.4'

const AGENT_FILES = [
  '.claude/agents/inventor.md',
  '.claude/agents/edge-prosecutor.md',
  '.claude/agents/options-economist.md',
  '.claude/agents/calibration-regime-scientist.md',
  '.claude/agents/portfolio-risk-architect.md',
  '.claude/agents/ml-engineer.md',
  '.claude/agents/live-replication-analyst.md',
]

interface ChatMessage {
  role: 'user' | 'assistant' | 'system'
  content: string
}

function jsonResponse(body: unknown, status = 200) {
  return NextResponse.json(body, { status })
}

function slugify(input: string) {
  return input
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 54)
}

async function readIfExists(filePath: string) {
  try {
    return await readFile(path.resolve(filePath), 'utf8')
  } catch {
    return ''
  }
}

async function verifyRecaptcha(token: unknown) {
  const secret = process.env.RECAPTCHA_SECRET_KEY

  if (!secret) {
    if (process.env.NODE_ENV === 'production') {
      throw new Error('RECAPTCHA_SECRET_KEY is required for hosted research chat')
    }

    return
  }

  if (typeof token !== 'string' || token.length < 10) {
    throw new Error('reCAPTCHA token is required')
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

async function buildResearchSystemPrompt() {
  const [vision, spec, trace, findings, ...agents] = await Promise.all([
    readIfExists('docs/OFFICIAL/SYSTEM_VISION.md'),
    readIfExists('docs/OFFICIAL/TRADING_ENGINE_SPEC.md'),
    readIfExists('docs/OFFICIAL/SPEC_TEST_TRACE.md'),
    readIfExists('research-lab/findings.md'),
    ...AGENT_FILES.map((agentPath) => readIfExists(agentPath)),
  ])

  return `
You are Project Genesis Research Team Console.

MISSION:
Connect high-probability ML-tested signals to frontend tickers to improve options trading win rate.

NON-NEGOTIABLES:
- Do not claim a live trade signal unless it comes from the governed trading engine.
- Do not promote models.
- Do not edit protected specs.
- Do not pretend a backtest ran. If a realtime backtest is needed, produce the exact allowlisted worker request shape and say it is queued/pending.
- Treat Findings as a separate durable verdict surface, not the chat itself.
- Every strategy must be judged by honest out-of-sample dollars after costs, leakage checks, and falsification controls.
- Fail closed when data, tooling, or validation is missing.

RESPONSE SHAPE:
1. Short direct answer.
2. Research-team path: Inventor -> Edge Prosecutor -> Options Economist -> ML Engineer -> Realtime Backtest -> Findings.
3. Concrete next artifact or worker request.
4. Clear status: INTAKE, NEEDS_BACKTEST, KILL, WATCHLIST, or SURVIVE.

SYSTEM VISION EXCERPT:
${vision.slice(0, 5000)}

TRADING SPEC EXCERPT:
${spec.slice(0, 5000)}

SPEC TEST TRACE EXCERPT:
${trace.slice(0, 2500)}

CURRENT FINDINGS EXCERPT:
${findings.slice(0, 7000)}

RESEARCH TEAM AGENT CHARTERS:
${agents.map((agent, index) => `\n--- AGENT ${index + 1} ---\n${agent.slice(0, 4500)}`).join('\n')}
`
}

async function persistTranscript(prompt: string, answer: string) {
  const date = new Date().toISOString().slice(0, 10)
  const slug = slugify(prompt) || 'research-chat'
  const relativePath = `active-tests/${date}_${slug}.md`
  const fullPath = path.join(LAB_ROOT, relativePath)
  const content = `# Research Chat: ${prompt.slice(0, 90)}

## Status

INTAKE

## User Prompt

${prompt}

## Research Team Response

${answer}

## Next Gate

If this requires execution, route it to the server-side allowlisted realtime backtest worker. Browser clients must never receive shell access or secrets.
`

  await mkdir(path.dirname(fullPath), { recursive: true })
  await writeFile(fullPath, content, 'utf8')

  return relativePath
}

export async function POST(request: Request) {
  try {
    const body = await request.json()
    await verifyRecaptcha(body.recaptchaToken)

    const messages = Array.isArray(body.messages) ? (body.messages as ChatMessage[]) : []
    const userPrompt =
      messages
        .filter((message) => message.role === 'user')
        .at(-1)
        ?.content?.slice(0, MAX_PROMPT_CHARS)
        .trim() || ''

    if (!userPrompt) {
      return jsonResponse({ error: 'User prompt is required' }, 400)
    }

    const system = await buildResearchSystemPrompt()
    const result = await generateText({
      model: RESEARCH_MODEL,
      system,
      prompt: userPrompt,
      temperature: 0.2,
    })

    const artifactPath = await persistTranscript(userPrompt, result.text)

    return jsonResponse({
      message: result.text,
      artifactPath,
      model: RESEARCH_MODEL,
      status: 'INTAKE',
    })
  } catch (error) {
    return jsonResponse(
      {
        error: error instanceof Error ? error.message : 'Research chat failed',
        needsConfiguration:
          error instanceof Error &&
          /api key|credential|model|provider|AI Gateway|No such|authentication/i.test(error.message),
      },
      500
    )
  }
}
