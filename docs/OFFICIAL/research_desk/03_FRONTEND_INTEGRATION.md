# Research Desk — Frontend Integration Plan

**Author:** Frontend seat · **Date:** 2026-06-23 · Connected to `02_ARCHITECTURE.md`

North star: a restrained, ChatGPT-simple interface where it is **structurally impossible** to show a
user a winning number that hasn't passed the automatic honesty audit. The current UI is a facade; this
plan replaces it to fit the architect's thin-Vercel / durable-Supabase / operator-worker topology.

---

## 1. What exists today (grounded)

**Stack actually in use:** Next.js 16 App Router (`next ^16.0.10`, build pinned `--webpack`), React 19,
TypeScript. **Tailwind CSS v4** via `@import "tailwindcss"` in `app/globals.css` (no shadcn, no
component library — inline utilities + a few bespoke `.trading-card`/glow classes). `Inter` font; root
bg `#0B0E11`. `ai` SDK present (used only for the facade). Data layer: Prisma + `@supabase/supabase-js`,
singleton at `src/lib/prisma.ts`, repository pattern at `src/repositories/predictionsRepository.ts`.
**No streaming anywhere** — grep for `EventSource|text/event-stream|ReadableStream` in `app/`+`src/`
returns nothing. Zustand is a dep but unused here.

**What the user sees on `/` (`app/page.tsx`):** a ChatGPT-ish single page — "Test the edge." headline →
textarea composer → on submit, six static pipeline chips (`Inventor → … → Findings`, `:29–36`) + a
message thread. A drawer lists `research-lab/` files ("Previous Chats") + a "Findings" card. reCAPTCHA
v3 loaded conditionally (`:196–201`).

**What actually happens on submit — the facade:** `sendMessage()` (`:136–188`) POSTs to
`/api/research/chat`, which verifies reCAPTCHA, builds a system prompt from charter `.md` files
(`:78–123`), calls **one** `generateText({ model: 'openai/gpt-5.4', … })` (`:173–178`), writes the prose
to `research-lab/active-tests/<date>_<slug>.md` with a hardcoded `INTAKE` status (`:130–153`), and
returns `{ message, artifactPath, status:'INTAKE' }`. The drawer is served by `/api/research-lab`, which
reads/writes the **Vercel filesystem** — ephemeral, shared across all visitors, not per-user.

**What we can build on:** the ledger pattern (`predictionsRepository.ts` — generation-time write never
carries an outcome; resolve is backfill-only; idempotent upsert) and the cron-auth idiom
`requireCron()` (`app/api/v2/swing/resolve/route.ts:~168` — `Authorization: Bearer ${CRON_SECRET}`).
**Not yet existing:** `research_users/jobs/progress/findings` tables, and the `run_desk.py` worker
entrypoint. The UI must enqueue against them as a *contract*, not assume they run.

---

## 2. The minimalistic UI design

Aesthetic: **terminal-grade, not AI-template.** Single accent, monospace for all numbers/verdicts/dates,
generous whitespace, no gradients/glows/emoji on the research surface (drop the radial/emerald glows at
`app/page.tsx:~203`). It should read like an instrument. The honesty law is enforced **in the component
layer**, not by trust.

### 2.1 Onboarding — "what's your name?" → real userId
Full-screen single prompt, "What should we call you?", Enter to continue. On submit,
`POST /api/research/session { displayName }` → server mints a `userId` UUID, upserts `research_users`,
sets an **HttpOnly, Secure, SameSite=Lax** signed cookie `rd_uid=<userId>`. **The cookie is the
principal; the name is cosmetic** (non-unique, editable). Not localStorage — a display name is spoofable
and not a real principal; findings must be namespaced to a server-trusted id. Returning user: the root
layout (server component) reads `rd_uid`; if valid, skip onboarding and hydrate. 30-day rolling cookie,
no password/email friction.

### 2.2 The chat surface (two-pane, ChatGPT layout)
- **Left rail (collapsible):** "New research" + this user's prior threads from Supabase (newest first),
  each with a tiny verdict pill (`KILL/WATCHLIST/SURVIVOR/INTAKE`). Replaces today's global-filesystem
  drawer.
- **Main column:** thread + bottom-pinned composer (Enter to send, Shift+Enter newline).
- **Submit enqueues, it does not answer:** `POST /api/research/chat` → returns a `jobId`. The user
  message renders immediately; a new assistant **job message** renders `QUEUED` and begins streaming.
- **Progress is live status, not prose:** the job message is a `JobProgress` stepper driven by SSE:
  `QUEUED → RUNNING · leakage audit → RUNNING · honest backtest → VERDICT`. Each step: spinner while
  active, check when done, the worker's short status line. **No free-text "the team thinks…" is ever
  synthesized client-side.** The research *plan* (intake) may be text; any *number* arrives only inside
  a verdict event.

### 2.3 The Verdict Card — the honesty law made physical
`<VerdictCard>` is the **only** component permitted to render a quantitative claim, and it **cannot
render a number without a verdict.** Enforced by a discriminated union where the number and the stamp
are the same object:

```ts
type Verdict =
  | { kind: 'INTAKE';    plan: string }                       // NO number field exists
  | { kind: 'KILL';      claim: Claim; auditId: string; evalWindow: string }
  | { kind: 'WATCHLIST'; claim: Claim; auditId: string; evalWindow: string }
  | { kind: 'SURVIVOR';  claim: Claim; auditId: string; evalWindow: string }

type Claim = {
  metric: string                                   // "net win rate", "expectancy/trade"
  value: number                                    // the number — ONLY reachable via a stamped verdict
  ci?: [number, number]
  auditVerdict: 'leakage_clean' | 'leakage_found'  // machine stamp, REQUIRED
  auditStampedAt: string                           // ISO — proves the WORKER, not the browser, computed it
}
```

- `INTAKE` has **no `claim` field at all** — the type system makes attaching a number to an unaudited
  finding impossible. The card shows a `NOT YET TESTED` chip + the plan text, **no percentage**.
- A stamped verdict renders the number **fused to** its verdict pill + eval-window date on one line:
  `SURVIVOR · net win 74% · CI [61,84] · leakage-clean · eval 2021-01→2025-12 · audit #a3f1`.
  Color by verdict is the only place color carries meaning.
- **Render-time guard (defense in depth):** the card renders a hard error if `kind !== 'INTAKE'` and the
  stamp (`auditVerdict` / `auditStampedAt`) is missing — a number without a machine stamp **fails to
  render**. Unit-tested.
- The number is **never** lifted out of `<VerdictCard>` into thread text, rail pills, or tooltips. There
  is **one** code path from "a number" to "the screen," and it runs through the stamp check.

### 2.4 Per-user findings history
A "Findings" view lists this user's *resolved* findings from `GET /api/research/findings` (userId from
the cookie, never the query — server-namespaced), each a compact `<VerdictCard>`. One user never sees
another's. `research-lab/findings.md` remains the *operator's* corpus; the user surface is Supabase-backed.

### 2.5 "Pass over to the research team" affordance
Appears **only** on `SURVIVOR` cards. One button: **"Send to research team →"** →
`POST /api/research/findings/promote { jobId }`. The server re-validates the stored verdict is genuinely
`SURVIVOR` + `leakage_clean` before flagging it for operator review — the button is a request, not the
authority. KILL/WATCHLIST can't be promoted; a forged request is rejected.

---

## 3. Frontend↔backend contract (connect-to-the-architect deliverable)

Vercel may only **(a) enqueue** and **(b) render what the worker wrote to Supabase.** No route calls
`generateText()` to produce a verdict.

| Route | Method | Req → Res | Status |
|-------|--------|-----------|--------|
| `/api/research/session` | POST | `{ displayName }` → `{ userId, displayName }` (sets `rd_uid` cookie) | **BUILD** |
| `/api/research/chat` | POST | `{ question }` (userId from cookie) → `{ jobId, status:'QUEUED'\|'INTAKE', plan }` — **no LLM, no number** | **REPLACE** |
| `/api/research/stream?jobId=` | GET (SSE) | → progress events (schema below) | **BUILD** |
| `/api/research/findings` | GET | (userId from cookie) → `{ findings: Verdict[] }` | **BUILD** |
| `/api/research/findings/promote` | POST | `{ jobId }` → `{ ok, status:'HANDED_OFF' }` \| 4xx | **BUILD** |
| `/api/research/jobs/callback` | POST | worker → Supabase progress/verdict; guarded by `requireCron()` | **BUILD (internal)** |
| `/api/research-lab` (filesystem) | — | retire from the user surface (operator-only or delete) | **RETIRE** |

**SSE event schema** (`Content-Type: text/event-stream`, Node-runtime `ReadableStream`; the server
**polls** `research_jobs`/`research_progress` and emits the rows the worker wrote — it never computes
status itself):

| `event:` | payload | lifecycle |
|----------|---------|-----------|
| `queued`  | `{ jobId, position }` | QUEUED |
| `running` | `{ jobId, stage:'leakage_audit', message }` | RUNNING (leakage audit) |
| `running` | `{ jobId, stage:'honest_backtest', message }` | RUNNING (honest backtest) |
| `verdict` | `{ jobId, verdict: Verdict }` (stamp included) | VERDICT |
| `error`   | `{ jobId, message }` | failed |
| `done`    | `{ jobId }` (closes stream) | terminal |

Each event carries `id:` = monotonic progress-row id, so a dropped SSE resumes via `Last-Event-ID`
without replaying or losing the verdict.

**How the contract guarantees the UI can't render a verdict the worker didn't compute:**
1. `auditVerdict`/`auditStampedAt` are written **only** by the worker via the `CRON_SECRET`-guarded
   callback → Supabase. No browser-reachable route writes them.
2. `<VerdictCard>` refuses to render a non-INTAKE card lacking a stamp (§2.3 guard, unit-tested).
3. The `Verdict` type makes "number without verdict" **unrepresentable** (`INTAKE` has no `claim`).
4. `/api/research/chat` is enqueue-only and imports no `ai`/`fs`; a CI grep bans `generateText` under
   `app/api/research/**`.

**New durable tables (mirror the ledger):** `research_users`, `research_jobs`, `research_progress`,
`research_findings` — each with a `006_research_desk.sql` migration following the `00X_*.sql` convention,
plus `researchJobsRepository.ts` / `researchUsersRepository.ts` following `predictionsRepository.ts`.

---

## 4. Implementation plan

### Component tree (App Router; server vs client)
```
app/layout.tsx                          (server) reads rd_uid cookie, passes session down
app/page.tsx                            (server shell) → <Onboarding/> or <ResearchApp/>
  components/research/Onboarding.tsx     (client) name prompt → POST /session
  components/research/ResearchApp.tsx    (client) two-pane shell, holds active jobId
    ResearchRail.tsx                     thread list from /findings
    ChatThread.tsx                       (client) renders messages
      UserMessage.tsx                    (presentational)
      JobMessage.tsx                     (client) owns one job; mounts useJobStream(jobId)
        JobProgress.tsx                  (stepper: QUEUED → leakage → backtest)
        VerdictCard.tsx                  the ONLY number-rendering component; stamp guard
    FindingsView.tsx                     list of compact VerdictCards
  Composer.tsx                           (client) textarea → POST /chat → appends JobMessage
```
Server components do the cookie read + initial findings fetch (fast first paint, no client secrets);
client components own interactivity + the SSE subscription.

### State + streaming hook
No Redux/Zustand needed — local state + one hook:
```ts
function useJobStream(jobId: string): {
  stage: 'queued'|'leakage_audit'|'honest_backtest'|'done'|'error'
  messages: string[]      // worker status lines
  verdict: Verdict | null // set ONLY by a `verdict` SSE event — the hook has NO path that constructs one
}
```
Opens `EventSource('/api/research/stream?jobId='+jobId)`, dispatches by event type, closes on
`done`/`error`, reconnects with `Last-Event-ID`. Thread/rail state = a `Map<jobId, JobState>` in
`ResearchApp`.

### Phased build order (matches the architect)
**Phase 0 — Intake-only UI (shippable on Vercel alone, no worker):**
1. `research_users` + `research_jobs` tables (migration + Prisma + repos).
2. `Onboarding` + `POST /api/research/session` (cookie identity).
3. **Replace `app/api/research/chat/route.ts`** (see below) → insert a `QUEUED` job row, return
   `{ jobId, status:'INTAKE', plan }` (static template).
4. `ResearchApp` / `ChatThread` / `Composer` / `VerdictCard` rendering **only** `INTAKE` cards labeled
   `NOT YET TESTED`. No streaming yet.
5. Per-user thread list via `GET /api/research/findings`.
→ **Deployable and honest:** user names themselves, asks questions, sees "not yet tested" intake; no
number can appear because no `claim` exists.

**Phase 1 — Streaming + verdicts (once `run_desk.py` worker + queue exist):**
6. `research_progress` + `research_findings` tables; `POST /api/research/jobs/callback` (cron-guarded).
7. `GET /api/research/stream` (SSE) + `useJobStream` + `JobProgress` stepper.
8. Light up `VerdictCard` for KILL/WATCHLIST/SURVIVOR with the stamp guard + unit test.
9. `promote` route + "Send to research team" on SURVIVOR cards.
→ Full parity: the UI renders exactly what the operator's worker computed.

### Exactly what changes in `app/api/research/chat/route.ts` (the facade-kill)
- **Remove:** `import { generateText } from 'ai'` (`:1`); the `RESEARCH_MODEL` const (`:11`);
  `buildResearchSystemPrompt()` + its file reads (`:78–123`); the `generateText(...)` call (`:173–178`);
  the transcript `writeFile`s (`:125–153`).
- **Keep:** `verifyRecaptcha` (`:48–76`) — but make it fail closed in any deployed env.
- **Replace the handler body:** read `userId` from `rd_uid` (401 if missing), validate `question`,
  `INSERT` a `research_jobs` row via `researchJobsRepository`, enqueue for the worker, return
  `{ jobId, status, plan }`. The route then imports neither `ai` nor `fs` — the facade is gone at the
  import level, and a CI grep asserts `generateText` never reappears under `app/api/research/**`.

---

## 5. Frontend "not ready for production" blockers (file:line)

1. **UI presents LLM prose as validated research** — `app/page.tsx:136–188` renders one
   `generateText()` (`app/api/research/chat/route.ts:173–178`) as the "Research Team Response." Any
   number is unaudited/uncoupled. **Blocker until §4 facade-kill.**
2. **No user identity** — no `userId` in `app/page.tsx`; "Previous Chats" (`:55–59, 262–279`) lists a
   **global, shared, ephemeral** filesystem (`/api/research-lab`, `:77–107`). Every visitor sees every
   other's artifacts. **Blocker:** cookie session + `research_users`.
3. **No streaming / no real job lifecycle** — zero SSE in `app/`+`src/`; the six `pathSteps` chips
   (`app/page.tsx:29–36, 351–358`) are static decoration that always render the same boxes. **Blocker:**
   `/api/research/stream` + `useJobStream`.
4. **Numbers can render naked** — assistant bubble is free-text `<pre>{message.content}` (`:~372`); any
   percentage prints with no verdict/eval-window/stamp. No `<VerdictCard>`, no type preventing it.
   **Blocker:** the stamped `Verdict` union + render guard.
5. **"Findings" is a single global markdown file** — the drawer reads `research-lab/findings.md`
   (`:95–106`), the operator's corpus on ephemeral disk, identical for all visitors. No
   `research_findings` table. **Blocker:** Supabase-backed, cookie-namespaced findings.
6. **reCAPTCHA half-wired / fails open** — `NEXT_PUBLIC_RECAPTCHA_SITE_KEY` read at `:44`, script loads
   only if present (`:196`); when absent the UI runs in "Local mode" (`:335`) and `verifyRecaptcha`
   **skips outside production** (`app/api/research/chat/route.ts:51–57`). On a Vercel preview the enqueue
   endpoint is unprotected. **Blocker:** fail closed in any deployed env + per-user rate limiting.
7. **No worker/queue yet (dependency)** — `research-lab/run_desk.py` doesn't exist; `research-lab/` is
   just artifact folders + `findings.md`. Streaming/verdict surfaces have nothing to render until the
   worker lands. **Mitigation:** Phase 0 ships intake-only and is honest without the worker.
8. **Filesystem writes on Vercel** — both research routes `writeFile` via `fs/promises`
   (`chat:149–159`, `research-lab:158–159`) — non-durable per-instance. All state must move to Supabase.
9. **Aesthetic (minor)** — gradient/glow/emoji flourishes (`app/page.tsx:~203`,
   `app/dashboard/page.tsx:~516`) read as generic AI-template; strip for the restrained instrument look.

---

### TL;DR
Today: a single-`generateText()` facade rendered as validated research, no identity, no streaming, no
verdict coupling, global ephemeral "findings." The plan: a two-pane ChatGPT-simple UI on the existing
**Tailwind v4 / Next 16 / React 19** stack where (1) identity is a cookie-bound UUID, (2)
`POST /api/research/chat` becomes **enqueue-only**, (3) progress streams via SSE as a real
`QUEUED → leakage → backtest → verdict` stepper, and (4) the **only** number-rendering component is a
`<VerdictCard>` whose type makes "number without machine-stamped verdict" *unrepresentable* and whose
guard fails closed — so a winning number that hasn't passed the auto-audit literally cannot reach the
screen. Phase 0 (intake-only) ships on Vercel alone; Phase 1 lights up once the worker writes stamped
verdicts to Supabase via a `CRON_SECRET`-guarded callback (idiom already at
`app/api/v2/swing/resolve/route.ts:~168`).
