#!/usr/bin/env python3
# [ml-engineer 2026-06-23] Research-desk POLLER loop (operator-laptop host).
# Reason: atomically claim one QUEUED research_jobs row, drive run_desk.run_desk on it, loop. Concurrency
#         1. Same script the operator runs by hand (run_desk) = structural terminal<->UI parity. The
#         poller NEVER writes a verdict to the DB directly; it only claims/transitions jobs and lets
#         run_desk POST progress/verdicts through the CRON_SECRET-guarded callback (the sole write path).
# Revisit: raise concurrency only with a per-job advisory lock; add quotas before exposing publicly.
"""
desk_worker.py — the operator-run poller.

Polls research_jobs via DATABASE_URL, atomically claims ONE QUEUED job (FOR UPDATE SKIP LOCKED) and sets
it RUNNING, then invokes run_desk.run_desk(jobId, question). Loops. Concurrency 1. Clean SIGINT shutdown.

The claim is atomic so two pollers never grab the same job:
    UPDATE research_jobs SET status='RUNNING', updated_at=now()
    WHERE id = (SELECT id FROM research_jobs WHERE status='QUEUED'
                ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED)
    RETURNING id, question;

If run_desk fails to even POST an error (e.g. the app is unreachable), the poller marks the job ERROR
directly via DB so it does not get re-claimed forever. (run_desk's own happy/error paths transition the
job via the callback; this DB fallback is only for the case where the callback itself was unreachable.)

ENV (from .env.vercel.local or process env; never hardcoded):
    DATABASE_URL  — Supabase Postgres (REQUIRED)
    CRON_SECRET   — passed through to run_desk for the callback
    RESEARCH_APP_URL — callback base (default http://localhost:3000)

Run:
    ml/venv/bin/python research-lab/desk_worker.py            # poll forever
    ml/venv/bin/python research-lab/desk_worker.py --once     # claim+run at most one job, then exit
    ml/venv/bin/python research-lab/desk_worker.py --interval 5
"""
from __future__ import annotations

import os
import sys
import time
import signal
import argparse
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import run_desk as RD  # reuse the SAME entrypoint the operator runs by hand (parity)

try:
    import psycopg2
    import psycopg2.extras
except Exception:  # pragma: no cover
    psycopg2 = None


_STOP = False


def _on_sigint(signum, frame):
    global _STOP
    _STOP = True
    print("\n[desk_worker] SIGINT received — finishing current job then shutting down cleanly.", flush=True)


def sanitize_dsn(url: str) -> str:
    """Strip Prisma/pooler-only query params (pgbouncer, connection_limit, schema, pool_timeout) that
    libpq/psycopg2 rejects. The DATABASE_URL in .env.vercel.local is a Prisma pooler DSN; psycopg2 wants
    a plain libpq URI. We keep only params libpq understands (sslmode, options, etc.)."""
    parts = urlsplit(url)
    libpq_ok = {"sslmode", "options", "connect_timeout", "application_name",
                "target_session_attrs", "gssencmode", "channel_binding"}
    kept = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k in libpq_ok]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(kept), parts.fragment))


def get_database_url() -> str:
    env = RD.load_env()  # also returns CRON_SECRET / RESEARCH_APP_URL; we only need DATABASE_URL here
    file_env = RD._load_dotenv(os.path.join(REPO, ".env.vercel.local"))
    url = os.environ.get("DATABASE_URL") or file_env.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL unset (not in env nor .env.vercel.local).")
    # ensure run_desk's callback env is populated in this process too
    if env["CRON_SECRET"] and not os.environ.get("CRON_SECRET"):
        os.environ["CRON_SECRET"] = env["CRON_SECRET"]
    if not os.environ.get("RESEARCH_APP_URL"):
        os.environ["RESEARCH_APP_URL"] = env["RESEARCH_APP_URL"]
    return sanitize_dsn(url)


def claim_one(conn) -> tuple[str, str] | None:
    """Atomically claim the oldest QUEUED job -> RUNNING. Returns (jobId, question) or None."""
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE research_jobs
               SET status = 'RUNNING', updated_at = now()
             WHERE id = (
                   SELECT id FROM research_jobs
                    WHERE status = 'QUEUED'
                    ORDER BY created_at
                    LIMIT 1
                    FOR UPDATE SKIP LOCKED
             )
         RETURNING id, question;
            """
        )
        row = cur.fetchone()
    conn.commit()
    if not row:
        return None
    return (str(row[0]), row[1])


def mark_error(conn, job_id: str, message: str) -> None:
    """DB fallback ONLY for when run_desk could not reach the callback to report the error itself.
    (The callback is the normal status authority; this prevents a stuck RUNNING row.)"""
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE research_jobs SET status='ERROR', updated_at=now() WHERE id=%s AND status='RUNNING';",
                (job_id,),
            )
        conn.commit()
        print(f"[desk_worker] job {job_id} marked ERROR via DB fallback: {message[:160]}", flush=True)
    except Exception as e:
        conn.rollback()
        print(f"[desk_worker] FAILED to mark job {job_id} ERROR: {e}", flush=True)


def run_loop(interval: float, once: bool) -> int:
    if psycopg2 is None:
        print("[desk_worker] psycopg2 not installed in this interpreter. "
              "Use ml/venv/bin/python (psycopg2-binary installed there).", flush=True)
        return 1

    url = get_database_url()
    conn = psycopg2.connect(url)
    conn.autocommit = False
    print(f"[desk_worker] connected. polling research_jobs every {interval:.1f}s "
          f"(concurrency=1, app={os.environ.get('RESEARCH_APP_URL')}). Ctrl-C to stop.", flush=True)

    n_done = 0
    try:
        while not _STOP:
            try:
                claimed = claim_one(conn)
            except Exception as e:
                conn.rollback()
                print(f"[desk_worker] claim error (will retry): {e}", flush=True)
                time.sleep(interval)
                continue

            if claimed is None:
                if once:
                    print("[desk_worker] --once: no QUEUED job. Exiting.", flush=True)
                    break
                # idle wait, but stay responsive to SIGINT
                for _ in range(max(1, int(interval))):
                    if _STOP:
                        break
                    time.sleep(1)
                continue

            job_id, question = claimed
            print(f"\n[desk_worker] claimed job {job_id} (RUNNING). question={question!r}", flush=True)
            try:
                out = RD.run_desk(job_id, question, dry_run=False)
                if "error" in out:
                    print(f"[desk_worker] job {job_id} ended with {out['error']} "
                          f"(run_desk posted the 'error' progress + ERROR status via callback).", flush=True)
                else:
                    print(f"[desk_worker] job {job_id} DONE -> {out['kind']} "
                          f"(verdict posted via callback).", flush=True)
                n_done += 1
            except Exception as e:
                # run_desk should catch its own errors and POST 'error'; this is the last-resort net for
                # a callback-unreachable failure so the job doesn't stay RUNNING forever.
                print(f"[desk_worker] run_desk raised unexpectedly for {job_id}: {e}", flush=True)
                mark_error(conn, job_id, str(e))

            if once:
                break
    finally:
        conn.close()
        print(f"[desk_worker] shut down cleanly. processed {n_done} job(s).", flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser(description="Research-desk poller (operator-laptop, concurrency 1).")
    ap.add_argument("--interval", type=float, default=5.0, help="poll interval seconds (default 5)")
    ap.add_argument("--once", action="store_true", help="claim+run at most one job, then exit")
    args = ap.parse_args()

    signal.signal(signal.SIGINT, _on_sigint)
    signal.signal(signal.SIGTERM, _on_sigint)
    sys.exit(run_loop(args.interval, args.once))


if __name__ == "__main__":
    main()
