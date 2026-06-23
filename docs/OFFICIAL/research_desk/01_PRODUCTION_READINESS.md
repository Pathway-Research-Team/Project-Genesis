# Research Desk — Why This Is NOT Ready For Production

**Date:** 2026-06-23 · **Verdict:** Not shippable. This is a skeleton of a feature, not a feature.
**Scope:** the user-facing research desk (`app/api/research/*`, `app/page.tsx`, `research-lab/`).

Everything below is grounded in the actual code. Items are ordered by severity:
**P0 = the product lies or loses data** · **P1 = unsafe/abusable to expose** · **P2 = correctness/hardening.**

---

## P0 — The product lies or loses data

### P0-1 · The UI is a facade — LLM prose presented as validated research
- **Evidence:** `app/api/research/chat/route.ts:~173` calls `generateText({ model: RESEARCH_TEAM_MODEL, ... })`
  with the seven agent charter `.md` files read in as text (`:~78–123`, each truncated to ~4500 chars).
  No agent runs, no tool executes, no backtest, no leakage audit. `app/page.tsx:136–188` renders the
  result as the "Research Team Response."
- **Why it blocks:** any number the model emits is unaudited and uncoupled to a verdict — the exact
  thing the mission forbids. The system *looks* like the 7-seat desk and is actually one chat completion.
- **Required:** the chat route becomes **enqueue-only**; real work happens on the operator worker
  (see `02_ARCHITECTURE.md`). A CI grep should ban `generateText` under `app/api/research/**`.

### P0-2 · The route is instructed to fake a queue
- **Evidence:** system prompt at `app/api/research/chat/route.ts:~97`: *"Do not pretend a backtest
  ran… say it is queued/pending."* There is no queue and nothing to pend on.
- **Why it blocks:** it manufactures the *appearance* of pipeline rigor with none behind it.
- **Required:** delete that instruction until a real queue + worker exist (Phase 0 = honest "intake only").

### P0-3 · No automatic leakage audit on the user flow
- **Evidence:** findings are persisted as raw text (`:~150`) with a hardcoded `## Status … INTAKE`
  header — no call to `ml/promote_models.py` or any audit. The only automated leak check that exists,
  `ml/tests/unit/test_ensemble_weight_no_leak.py`, is a *pytest regression test*, not a gate on findings.
  `ml/promote_models.py` (the real gate, lines ~9–19) is **operator-run only**.
- **Why it blocks:** violates the hard invariant — *"any high-probability finding MUST be automatically
  audited for pipeline leakage and re-backtested with 100% honesty, without the user asking."*
- **Required:** a non-bypassable harness stage that force-routes any quantitative claim through the
  edge-prosecutor falsification battery + an honest day-block backtest, and **blocks** the SURVIVOR
  label until it passes.

### P0-4 · "100% honest backtest" is not enforced — losing trades can silently vanish
- **Evidence:** there is no backtest in the UI path at all; and historically, dishonest backtests are
  this project's #1 killer (per MEMORY: the condor "survivor" was a `np.clip` settlement bug that
  booked max-loss days as profits, ~3.6× inflation; the V6 "survivor" was retracted for a 59-min
  decision-bar lookahead).
- **Why it blocks:** the user explicitly requires that the backtest **never cut out positive wins** and
  be 100% true — the system must prove, not assert, this.
- **Required:** the honest-backtest harness must assert **trade-count continuity and date-range
  continuity** (no dropped trades, no truncated window) as invariants that fail the job if violated.

### P0-5 · Findings persist to Vercel's ephemeral filesystem — they evaporate
- **Evidence:** `app/api/research/chat/route.ts:~150` and `app/api/research-lab/route.ts:~158`
  `writeFile` to local disk. On Vercel, the function filesystem is per-instance and wiped on cold
  start / redeploy.
- **Why it blocks:** "user → their findings, persisted to the local repo" is currently **false** — the
  writes vanish and never reach the operator's git repo. `research-lab/` is neither tracked nor
  gitignored; it is a pure local-laptop artifact of the *operator's* machine.
- **Required:** durable state in Supabase (mirror `src/repositories/predictionsRepository.ts`); the
  per-user "local repo" persistence is only real on the operator worker's checkout.

### P0-6 · No per-user identity or namespacing
- **Evidence:** no `userId` anywhere in `app/page.tsx`; the chat route accepts `{ messages,
  recaptchaToken }` only (`:~157`) — no user. "Previous Chats" lists files from the **global, shared**
  `research-lab/` tree (`app/api/research-lab/route.ts:~77–107`). Every visitor sees every other
  visitor's research.
- **Why it blocks:** the "what's your name? → your findings" flow does not exist, and it is a
  multi-tenant data-leak between strangers.
- **Required:** a cookie-bound `userId` (UUID) + `research_users` table + server-side namespacing of
  all reads/writes (see `03_FRONTEND_INTEGRATION.md §2.1`).

### P0-7 · No backtest backend reachable from the UI
- **Evidence:** the research routes contain no HTTP client to the ML server; `NEXT_PUBLIC_ML_SERVER_URL`
  is never imported there. The Render service serves **predictions only** (gunicorn, 120s timeout,
  2 workers; `ml/predict_server.py` is explicitly **DEPRECATED/quarantined** at its header). There is
  no path from "user asks" → "a real backtest runs" → "honest result returned."
- **Why it blocks:** the desk cannot actually test anything for a user.
- **Required:** the long-running operator worker + job queue described in `02_ARCHITECTURE.md`
  (backtests run minutes–hours; they cannot live in a Vercel function's 300s cap).

---

## P1 — Unsafe or abusable to expose publicly

### P1-1 · No rate limiting / cost control
- **Evidence:** no rate limiter on `/api/research/chat` or `/api/research-lab`. Each call hits a paid
  LLM today, and would trigger minutes-long CPU backtests once the worker exists.
- **Why it blocks:** a public ChatGPT-style box over a heavy backtest engine is a trivial DoS / cost bomb.
- **Required:** per-user job quotas, concurrency caps, queue backpressure.

### P1-2 · reCAPTCHA not configured + fails open outside production
- **Evidence:** `RECAPTCHA_SECRET_KEY` is **not set on Vercel** (verified) and
  `NEXT_PUBLIC_RECAPTCHA_SITE_KEY` has no value anywhere. In production a missing secret **throws**
  (`app/api/research/chat/route.ts:52–53`); outside production the check **silently returns**
  (`:~56`) — so any Vercel *preview* deploy runs the enqueue endpoint unprotected.
- **Why it blocks:** spam/abuse protection is either absent (preview) or breaks the route (prod).
- **Required:** supply the two keys **or** make reCAPTCHA optional by code; and fail **closed** in any
  deployed environment, not just `NODE_ENV==='production'`.

### P1-3 · Worker holds live keys + executes agent-generated shell
- **Evidence (design):** the operator worker will hold Polygon + Theta + Anthropic keys and a writable
  repo checkout while running agent-authored Bash against untrusted user prompts.
- **Why it blocks:** untrusted prompt → agent with shell access = remote-code-execution blast radius.
- **Required:** containerized/sandboxed worker, data-keys-only (no push rights, no prod credentials
  beyond data), allowlisted commands.

### P1-4 · `promote_models.py` gate has an open bypass
- **Evidence:** `ml/promote_models.py` header (~lines 21–27) warns its CI sha256 enforcement is
  **PENDING** — a manual `cp` into `ml/v6_models/` bypasses the gate.
- **Why it blocks:** productizing the "pass over to the research team" handoff before closing this
  widens an existing hole.
- **Required:** close the sha256 bypass before wiring promotion.

---

## P2 — Correctness / hardening

### P2-1 · Finding identity collisions
- **Evidence:** filenames are the prompt slug capped at 54 chars
  (`app/api/research/chat/route.ts:~37`). Two questions sharing a 54-char prefix overwrite each other.
- **Required:** UUID/job-id keyed findings (which the Supabase model gives for free).

### P2-2 · `findings.md` is a shared mutable global that the route never updates
- **Evidence:** the route *reads* `research-lab/findings.md` into its prompt (`:~83`) but only writes
  to `active-tests/<date>_<slug>.md`; the global SURVIVOR/KILLED corpus is stale relative to UI activity.
- **Required:** durable per-user findings in Supabase; keep `findings.md` as the operator corpus only.

### P2-3 · `RESEARCH_TEAM_MODEL` fallback may be an invalid id
- **Evidence:** falls back to `'openai/gpt-5.4'` (`:~11`). Once the facade is removed this is moot, but
  while it exists the route can fail at runtime if the model id is wrong for the gateway.
- **Required:** removed with the facade (Phase 0).

### P2-4 · Static "pipeline" chips imply progress that isn't real
- **Evidence:** `app/page.tsx:29–36, 351–358` always render the same six stage chips regardless of any
  real job state.
- **Required:** replace with the SSE-driven `QUEUED → leakage audit → honest backtest → verdict`
  stepper (see `03_FRONTEND_INTEGRATION.md`).

---

## Deployment / tracking reality (not a "bug," but it means none of this is live)

- `app/api/research/` and `app/api/research-lab/` are **untracked in git** — they exist only on disk and
  will be lost on a branch switch or `git clean`.
- The `research-team-agents` branch is **local only**; `origin` (GitHub) does not have it.
- The live Vercel **production deploy is 8 days stale** (commit `a54d9f6`, 2026-06-15) and does **not**
  contain the research desk. So even with keys set, nothing new is deployed.
- The seven real agents live as **Claude Code agent charters** in `.claude/agents/` — terminal-only,
  not web-callable.

---

## The production gate (what "ready" means)

This ships to outside users only when **all P0s are closed**, specifically:

1. The chat route is enqueue-only (facade removed; `generateText` banned in `app/api/research/**`).
2. A real operator worker runs `run_desk.py`, the same script the operator runs by hand (parity).
3. Every quantitative finding carries a **machine-stamped audit verdict** (leakage-clean + honest
   backtest with continuity assertions) or it does not render.
4. State is durable in Supabase and namespaced per cookie-bound user.
5. P1 safety (rate limits/quota, reCAPTCHA fail-closed, sandboxed worker) is in place before public exposure.

Until then, the honest shippable state is **Phase 0: intake-only** — capture the question, show the
research *plan*, label everything `NOT YET TESTED`, and show **no number at all**.
