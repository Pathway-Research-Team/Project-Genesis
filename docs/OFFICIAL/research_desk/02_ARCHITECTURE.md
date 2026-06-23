# Research Desk — Architecture Gap + Support Plan

**Author:** Architect seat · **Date:** 2026-06-23

What we're architecturally missing to turn the research team into a user-facing product, the
recommended target design, and a phased path. Built on one fact: **the UI research team is a facade**
(`app/api/research/chat/route.ts` = one `generateText()` with charters pasted as text; it runs no
agent, tool, backtest, or audit). Everything here flows from closing that.

---

## 1. Current architecture (as-is)

**Terminal flow (the real thing).** Operator runs Claude Code locally → invokes a real
`.claude/agents/*` seat (inventor, edge-prosecutor, ml-engineer, …) → that agent has
`tools: Read, Glob, Grep, Bash, …` → writes a throwaway script into `ml/experiments/` → runs it with
Bash against real Polygon/Theta data → reads the numbers → writes a verdict into
`research-lab/{killed,watchlist,survivors,reports}/`. The leakage gate is `ml/promote_models.py`: the
**only** writer to `ml/v6_models/`, re-running the holdout through the *serving* feature builder with
day-block CIs and an ≥80% / pop≥30 / CI-lower≥0.70 gate. Real rigor, real compute, real files —
**all on the operator's laptop.**

**UI flow (the facade).** Browser → Vercel Node function `POST /api/research/chat` → reCAPTCHA →
read charter `.md` files as text → **one** `generateText()` to `RESEARCH_TEAM_MODEL` via the Vercel
AI gateway → return prose → `writeFile` to `research-lab/active-tests/` on Vercel's **ephemeral,
read-only-at-runtime** filesystem.

**The parity gap, named.** Terminal = agents + tools + Bash + Python backtests + the promotion gate,
on a durable local repo. UI = a stateless LLM *describing* what those agents would do, on disposable
storage. The Render ML server serves **predictions only** — it does not train or backtest. The only
durable state today is the *prediction* ledger (Supabase via Prisma,
`src/repositories/predictionsRepository.ts`). Research *findings* are untracked local files. **The UI
literally cannot reach the machinery that makes the terminal honest.**

```
  AS-IS

  Terminal (operator laptop)                         UI (public)
  ┌───────────────────────────────┐                 ┌──────────────────────────────┐
  │ Claude Code → real .claude/    │                 │ Browser → Vercel function    │
  │   agents (tools: Bash, …)      │                 │   /api/research/chat         │
  │ → ml/experiments/*.py backtest │                 │ → ONE generateText() w/      │
  │ → ml/promote_models.py gate    │                 │   charters pasted as text    │
  │ → research-lab/*.md verdicts   │                 │ → writeFile to EPHEMERAL FS  │
  │   (durable local repo)         │                 │   (vanishes; shared globally)│
  └───────────────────────────────┘                 └──────────────────────────────┘
        REAL rigor, real compute                          a description of rigor
```

---

## 2. What we're missing (architecture gaps)

**(a) A real research-execution backend.** Nothing can run an agent + tools + backtest for a UI user.
The obvious hosts are ruled out: Vercel functions cap at 300s and backtests run minutes–hours, CPU/RAM
heavy; the Render web service is a 120s prediction server with no agent runtime. This must be a **new,
long-running, operator-controlled worker** — a process with the repo checked out, a Claude Agent SDK /
headless-CLI runtime, Polygon+Theta keys, and Python venvs. Call it the **Research Worker.**

**(b) Per-user identity + findings namespacing — and the filesystem contradiction.** The vision says
"persist to the local filesystem / git repo, namespaced per user." But Vercel's FS is ephemeral; the
current `writeFile` evaporates and is invisible to the operator's repo. **"Local-repo persistence" is
only achievable on the operator-run worker's checkout — which means the worker, not Vercel, owns user
state.** Missing: a `research_users` table (Supabase, mirroring the ledger), a per-user namespace
(`research-lab/users/<userId>/…` on the worker **and** a `research_findings` table for durable query),
and a session/identity primitive (the "what's your name?" prompt needs a real `userId`, not a string).

**(c) The automatic leakage-audit + honest-backtest gate as a first-class stage.** Today leakage rigor
lives in (i) a human ml-engineer's judgment, (ii) `promote_models.py`, and (iii) one unit test. **None
fire automatically on a UI finding.** Missing: a pipeline stage that detects "this is a high-probability
claim" and *unconditionally* runs the edge-prosecutor falsification battery + an honest day-block
backtest before any "we found something" reaches the user — and **blocks** the SURVIVOR label until it
passes. The project's own history (the `train_time_split.py` weight leak; the condor settlement-bug
3.6× inflation; the V6 decision-bar lookahead retraction) is the proof that *unaudited findings are
lies by default.*

**(d) A job/queue model with streaming progress.** No queue exists. Long backtests cannot run inside a
request. Missing: a durable job table + worker poller + a stream back to chat (SSE) so the user sees
`QUEUED → RUNNING leakage audit → RUNNING honest backtest → VERDICT`.

**(e) The "pass over to the research team" handoff.** Today this is a human dragging a file from
`watchlist/` to `survivors/`. Missing: a mechanical promotion that (1) fires only *after* the automatic
audit passes, (2) routes the candidate to the real `inventor → ml-engineer` gate, and (3) records it in
`INVENTOR_PROPOSALS.md` / `ARCHITECT_LOG.md` with provenance.

---

## 3. How to support it (recommended target design)

**Be opinionated: one execution path, invoked by both surfaces.** The only way to *guarantee*
terminal↔UI parity is to make the UI a thin client of the **same code** the operator runs — not a
reimplementation.

```
  TARGET

  Browser ──► Vercel (Next.js)            [THIN: auth, chat UI, SSE, enqueue]
              │  POST /api/research/chat   → writes a JOB row (Supabase), returns jobId
              │  GET  /api/research/stream → SSE, tails job progress from Supabase
              ▼
          Supabase Postgres (Prisma)       [DURABLE: users, jobs, progress, findings, verdicts]
              ▲   ▲
              │   │ polls jobs, writes progress + stamped verdicts
              │   ▼
          RESEARCH WORKER (operator-run, long-lived)   ◄── THE SAME EXECUTION PATH
              │   • repo checkout + Python venvs + Polygon/Theta keys
              │   • Claude Agent SDK headless → invokes the REAL .claude/agents/* seats
              │   • runs ml/experiments backtests + the promote_models.py-style gate
              │   • per-user namespace: research-lab/users/<userId>/ (+ mirror to Supabase)
              ▼
          Render ML server (predictions only, unchanged)
```

**Where heavy compute lives:** the Research Worker, full stop. Vercel never runs a backtest; it
enqueues and streams. This respects every locked anchor — the Next.js layer stays the anti-corruption
proxy; the Render server stays prediction-only.

**Parity guarantee (the central design choice):** define **ONE** entrypoint —
`research-lab/run_desk.py <jobId>` — that loads a user prompt, drives the real agent seats, and runs the
real backtests. The terminal operator runs it by hand; the worker runs the identical script off the
queue. Same agents, same `ml/experiments` harness, same gate, same data. **Parity isn't *maintained* —
it's *structural*, because there is only one path.** The chat route is forbidden from ever calling
`generateText` to *simulate* a verdict; it may only enqueue and report what the worker computed.

**Automatic, non-bypassable audit:** the audit is not a step the agent *chooses* — it's a wrapper the
entrypoint enforces. Any job whose output contains a quantitative win/accuracy/expectancy claim is
force-routed through:
1. **edge-prosecutor falsification controls** — regime-blind random-drop null, plain higher-cutoff
   baseline, SPY-autocorrelation dominance, White's Reality Check (the exact kills in this project's
   history);
2. **an honest day-block backtest that cannot drop losing trades** — encode "never cut positive wins"
   as an invariant: the harness asserts trade-count and date-range continuity (the settlement-bug
   lesson, mechanized).

A finding is stamped `KILL | WATCHLIST | SURVIVOR` *by the harness*, and the chat UI renders only that
stamped verdict. The schema couples the number to its audit verdict + evaluation-window date, or it
renders nothing — the project's published-number law, applied to every user finding.

**Per-user state:** Supabase `research_users` + `research_jobs` + `research_progress` +
`research_findings` (durable, queryable, mirrors `predictionsRepository.ts`). The worker *also* writes
`research-lab/users/<userId>/` for the git-repo persistence the vision wants and for operator
visibility — but **Supabase is the source of truth**; the FS mirror is a convenience, because only the
worker's FS is real.

**Streaming:** the worker writes progress rows; Vercel `/api/research/stream` SSE-tails them. No
long-held Vercel connection to the worker.

**Feasible on Vercel vs operator-worker — honestly:** Vercel CAN do auth, the chat UI, enqueue, SSE,
and reading findings from Supabase. Vercel CANNOT run agents, Bash, backtests, or persist a local repo.
**The product's entire honesty engine lives on the operator worker.** Anyone who says this ships "on
Vercel" is describing the facade.

---

## 4. Architectural "not ready for production" blockers (systems view)

1. **Parity facade (P0).** UI returns LLM prose labeled as research; prompt instructs it to *say* a
   backtest is queued when nothing queues. Ships the leakage-lie failure mode by construction.
2. **Ephemeral FS vs "local repo" persistence (P0).** UI writes to Vercel's disposable disk; findings
   vanish and never reach the operator's repo. "User → their findings, persisted" is currently false.
3. **No job/queue/worker (P0).** Nothing can run a real backtest for a user.
4. **No enforced audit gate on the UI path (P0).** The leakage gate exists only for *model promotion*
   and human agents; it never auto-fires on a user finding.
5. **Unbounded compute / abuse (P1).** A public box that triggers minutes-long backtests is a
   DoS/cost bomb; reCAPTCHA gates spam, not compute. Needs quotas, concurrency caps, backpressure.
6. **Secrets / blast radius (P1).** The worker holds data keys + a writable checkout while executing
   agent-generated Bash steered by untrusted prompts. Needs sandboxing, allowlisted commands, no push
   rights.
7. **Multi-tenant isolation (P1).** One shared `research-lab/` namespace; users can read/overwrite
   each other's findings.
8. **`promote_models.py` bypass still open (P2).** Its CI sha256 enforcement is PENDING — a manual
   `cp` into `ml/v6_models/` bypasses the gate. Close before wiring handoff.

---

## 5. Phased path

- **Phase 0 — Stop lying (days).** Strip the facade: the chat route must NOT emit quantitative
  verdicts. Reframe the UI as **intake only** — capture the question, return the research *plan*, label
  everything `INTAKE / NOT YET TESTED`. Delete the "say it's queued" prompt line until a queue exists.
  *Cheapest move that removes the dishonesty; shippable on Vercel alone.*
- **Phase 1 — Durable state + identity (1–2 wks).** `research_users` / `research_jobs` tables via
  Prisma (reuse the ledger pattern). Real `userId` behind "what's your name?". Move finding persistence
  off Vercel FS into Supabase. Per-user, durable, namespaced — *without* execution yet.
- **Phase 2 — The one true entrypoint + manual worker (2–3 wks).** Build `research-lab/run_desk.py
  <jobId>`: the single path the operator runs by hand AND the worker will run. Operator runs it manually
  first to prove the terminal and the soon-to-be worker invoke identical code. **The parity keystone —
  build it before any automation.**
- **Phase 3 — Worker + queue + streaming (2–4 wks).** Stand up the long-lived containerized worker
  (repo checkout, venvs, Claude Agent SDK headless). It polls `research_jobs`, runs `run_desk.py`,
  writes progress. Vercel enqueues + SSE-streams. Add per-user quotas + concurrency caps. Now a UI user
  triggers a *real* backtest.
- **Phase 4 — Non-bypassable audit gate (2–3 wks).** Wrap `run_desk.py` so any quantitative claim is
  force-routed through the falsification battery + honest backtest with continuity assertions. Verdict
  + window date stamped by the harness, stored on the finding, rendered by chat. **This is the
  product's reason to exist — do not ship Phase 3 to outside users without it.**
- **Phase 5 — Handoff + hardening (ongoing).** Mechanical "pass over": only SURVIVOR-stamped findings
  route to `inventor → ml-engineer`, recorded in `INVENTOR_PROPOSALS.md` / `ARCHITECT_LOG.md`. Close the
  `promote_models.py` sha256 bypass. Sandbox-harden the worker.

---

## Highest-leverage move

**The audit gate cannot live in the agent's reasoning — it must live in the harness, or it isn't a
gate.** Every leakage disaster in this project's history was found by *adversarial review after the
fact*, and in each case the generating agent believed it had a winner. If you let the same LLM that
proposes an edge also decide whether to audit it, you have rebuilt the exact failure mode. Make the
audit a **property of the execution path the researcher cannot route around**: the harness inspects the
output, sees a quantitative claim, and *mechanically* runs the falsification battery + continuity-
asserted backtest before the number is allowed to exist in the user's view. Encode *"a finding with a
win-rate but no attached machine-stamped audit verdict is a schema violation that fails to render."*
Build that assertion first (a few hundred lines around `run_desk.py`) and the rest of the product is
honest by construction. Skip it and you've built a faster, prettier way to generate lies.
