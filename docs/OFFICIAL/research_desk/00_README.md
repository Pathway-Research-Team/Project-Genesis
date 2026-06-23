# Research Desk → User-Facing Product

**Status as of 2026-06-23: NOT production-ready. Production readiness ≈ 0%.**

The goal: let outside users research the trading data/strategies like ChatGPT, against the
real research team, with their findings persisted per-user — and with the one non-negotiable
guarantee that **any high-probability finding is automatically audited for pipeline leakage and
re-backtested with 100% honesty before the user ever sees a number.**

## The one fact everything else follows from

The current UI "research team" is a **facade**. `app/api/research/chat/route.ts` is a single
`generateText()` call (line ~173) with the agent charter `.md` files pasted in as text. It runs
**no agent, no tool, no Bash, no backtest, no leakage audit**. Its own system prompt even tells it
to *say* a backtest is "queued" when nothing queues (line ~97). Findings are written to Vercel's
**ephemeral** filesystem (line ~150), shared across all visitors, never reaching the operator's repo.

This is precisely the failure mode the whole mission fears: **a system that reports a winning
strategy that is actually leakage.** Closing that gap is the entire job.

## The documents

| Doc | What it is | Owner |
|-----|-----------|-------|
| [`01_PRODUCTION_READINESS.md`](01_PRODUCTION_READINESS.md) | Every concrete reason this is not shippable, prioritized P0/P1/P2, with file:line evidence | Audit |
| [`02_ARCHITECTURE.md`](02_ARCHITECTURE.md) | What we're architecturally missing, the recommended target design, and a phased path | Architect |
| [`03_FRONTEND_INTEGRATION.md`](03_FRONTEND_INTEGRATION.md) | The minimalistic ChatGPT-style UI, the frontend↔backend contract, and the build plan | Frontend |

## The central design principle (read this even if you read nothing else)

> **The audit gate cannot live in the agent's reasoning — it must live in the harness, or it isn't
> a gate.** Every leakage disaster in this project's history (the `train_time_split.py` weight leak,
> the V6 decision-bar 59-minute lookahead, the 0DTE condor settlement bug with 3.6× inflation) was
> found by *adversarial review after the fact* — and in each case the generating agent believed it
> had a winner. If the same LLM that proposes an edge also decides whether to audit it, you have
> rebuilt the exact failure mode. The architecture's job is to make the audit a **property of the
> execution path that the researcher cannot route around.**

Concretely, this becomes a single law repeated at three layers:

- **Backend:** one execution entrypoint (`run_desk.py`) wraps every quantitative claim in a
  mandatory leakage + honest-backtest battery before a verdict can exist.
- **Data/contract:** a finding with a quantitative claim but no machine-stamped audit verdict is a
  **schema violation**.
- **Frontend:** the only component allowed to render a number (`<VerdictCard>`) cannot render one
  without its stamp — so an un-audited winning number **literally cannot reach the screen**.

## Parity (terminal == UI)

The only way to guarantee the terminal operator and the UI user get the *same* rigor is to make the
UI a **thin client of the same code**, not a second implementation. Both invoke the identical
`run_desk.py`: the operator by hand, the worker off a job queue. Parity isn't *maintained* — it's
*structural*, because there is only one path.
