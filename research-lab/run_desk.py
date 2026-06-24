#!/usr/bin/env python3
# [ml-engineer 2026-06-23] Research-desk ONE entrypoint: question -> framed spec -> stamped verdict.
# Reason: the single path the OPERATOR runs by hand AND the poller runs off the queue (structural parity,
#         architecture 02 §3). The number is STAMPED by desk_harness (deterministic) and POSTed to the
#         CRON_SECRET-guarded callback — never synthesized by an LLM. OUT_OF_SCOPE / assertion failure
#         posts an honest 'error', NEVER a verdict.
# [ml-engineer 2026-06-23] Wired into the shared catalog: verdicts carry archetype/title/summary (the
#         callback auto-adds a 'machine' catalog row); and a catalog-lookup REUSE path skips the re-run
#         when this fingerprint was already machine-verified, preserving the ORIGINAL auditStampedAt.
# Reason: the catalog number/stamp originate ONLY from the harness (miss) or the prior machine entry
#         (reuse) — never fabricated; reuse is a pure optimisation that falls back to a full run on any miss.
# Revisit: stable; the framer (desk_harness.frame) is the only swap point for an LLM framer later.
"""
run_desk.py — the research-desk worker entrypoint.

Usage:
    ml/venv/bin/python research-lab/run_desk.py <jobId> "<question>"
    ml/venv/bin/python research-lab/run_desk.py <jobId> "<question>" --dry-run   # print, do not POST

Flow (architecture 02 §3 + frontend contract 03 §3):
    frame(question) -> spec   (or OUT_OF_SCOPE -> honest 'error', no verdict)
    spec.fingerprint() -> auditId; GET catalog lookup. If a 'machine' entry exists for this fingerprint,
        REUSE its already-stamped number+CI+auditStampedAt (no re-run) and post it as this job's verdict.
    else: POST progress 'leakage_audit'  -> run_audit
          POST progress 'honest_backtest'-> run_backtest
          assemble the STAMPED verdict (kind + number + CI + auditVerdict + auditStampedAt by the harness)
    POST the verdict (carries archetype/title/summary so the callback auto-adds it to the shared catalog)
    POST progress 'done'      (closes the SSE stream)

Reuse is an OPTIMIZATION, never a correctness dependency: any lookup error/timeout falls back to a full
honest run. On reuse the number AND the original auditStampedAt come from the prior MACHINE catalog entry
(the same machine-stamped result, not a re-fabrication) — a new stamp is NEVER invented. On a miss the run
is identical to today; the callback then auto-adds the result so the NEXT identical question reuses.

Any assertion failure inside the harness (dropped trade, lookahead, truncation) propagates here and is
reported as progress stage 'error' with the assertion message — NEVER as a verdict. The number can only
exist when the honest backtest ran clean end to end.

ENV (read from .env.vercel.local or the process env; never hardcoded):
    CRON_SECRET       — bearer for the callback (REQUIRED to POST; --dry-run skips it)
    RESEARCH_APP_URL  — callback base URL (default http://localhost:3000)
"""
from __future__ import annotations

import os
import sys
import json
import argparse
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import desk_harness as H

try:
    import requests
except Exception:  # pragma: no cover
    requests = None


# --------------------------------------------------------------------------------------
# Catalog helpers: short human label + one-line plain-English takeaway for the shared catalog.
# These are PRESENTATION ONLY — they never touch the number, CI, or stamp.
# --------------------------------------------------------------------------------------
def _title_for(archetype: str, kind: str) -> str:
    """Short human label, e.g. 'daily_dip_in_uptrend'+'KILL' -> 'Daily Dip In Uptrend — KILL'."""
    pretty = " ".join(w.capitalize() for w in str(archetype).replace("-", "_").split("_") if w)
    return f"{pretty} — {kind}" if pretty else str(kind)


def _summary_for(kind: str, reason: str) -> str:
    """One-line plain-English takeaway. Condenses the harness 'reason' (already printed) to one clause."""
    reason = " ".join(str(reason).split())            # collapse whitespace/newlines
    first = reason.split(";")[0].strip() if reason else ""
    line = f"{kind}: {first}" if first else str(kind)
    return line if len(line) <= 200 else line[:197].rstrip() + "..."


def _verdict_from_catalog_entry(entry: dict) -> dict:
    """Reconstruct THIS job's verdict body from a prior MACHINE CatalogEntry — no re-fabrication.

    The number (value), CI, auditVerdict and the ORIGINAL auditStampedAt are taken verbatim from the
    machine entry; we do NOT invent a new stamp. Shape matches assemble_verdict() exactly so the callback
    persists it identically and re-upserts the same catalog row (idempotent on fingerprint).
    """
    ci = entry.get("ci")
    ci = list(ci) if isinstance(ci, (list, tuple)) else None
    return {
        "kind": entry.get("kind"),
        "claim": {
            "metric": entry.get("metric"),
            "value": entry.get("value"),                  # the prior MACHINE number, verbatim
            "ci": ci,
            "auditVerdict": entry.get("auditVerdict"),
            "auditStampedAt": entry.get("auditStampedAt"),  # ORIGINAL stamp preserved, not re-stamped
        },
        "auditId": entry.get("fingerprint"),              # == spec.fingerprint()
        "evalWindow": entry.get("evalWindow"),
        # auto-add fields so the callback re-upserts the same machine catalog row (idempotent).
        "archetype": entry.get("archetype"),
        "title": entry.get("title") or _title_for(entry.get("archetype", ""), entry.get("kind", "")),
        "summary": entry.get("summary"),
        "_meta": {"reused_from_catalog": True, "reused_fingerprint": entry.get("fingerprint")},
    }


# --------------------------------------------------------------------------------------
# Env loading: .env.vercel.local (DATABASE_URL/CRON_SECRET) then process env override.
# --------------------------------------------------------------------------------------
def _load_dotenv(path: str) -> dict:
    """Minimal .env reader (KEY=VALUE, ignores comments/blank/export). Process env wins over the file."""
    env: dict = {}
    if not os.path.exists(path):
        return env
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[len("export "):]
            if "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            env[k] = v
    return env


def load_env() -> dict:
    file_env = _load_dotenv(os.path.join(REPO, ".env.vercel.local"))
    # process env takes precedence over the file
    cron = os.environ.get("CRON_SECRET") or file_env.get("CRON_SECRET")
    app_url = (os.environ.get("RESEARCH_APP_URL") or file_env.get("RESEARCH_APP_URL")
               or "http://localhost:3000")
    return {"CRON_SECRET": cron, "RESEARCH_APP_URL": app_url.rstrip("/")}


# --------------------------------------------------------------------------------------
# Callback client — the worker's ONLY write path (CRON_SECRET-guarded).
# --------------------------------------------------------------------------------------
class Callback:
    def __init__(self, app_url: str, cron_secret: str | None, dry_run: bool = False):
        self.app_url = app_url
        self.url = f"{app_url}/api/research/jobs/callback"
        # lookup uses the SAME RESEARCH_APP_URL base as the verdict POST.
        self.lookup_url = f"{app_url}/api/research/catalog/lookup"
        self.secret = cron_secret
        self.dry_run = dry_run

    def lookup(self, fingerprint: str) -> dict | None:
        """GET the shared catalog for a prior MACHINE verdict on this fingerprint.

        Returns the CatalogEntry dict (source=='machine') if one exists, else None. Read-only and
        unauthenticated (no CRON_SECRET) — a public GET. REUSE IS AN OPTIMISATION: any error/timeout/
        non-200/non-machine payload returns None so the caller falls back to a full honest run. Never
        raises into the run path.
        """
        if self.dry_run or requests is None:
            return None
        try:
            r = requests.get(self.lookup_url, params={"fingerprint": fingerprint}, timeout=10)
            if r.status_code != 200:
                return None
            entry = (r.json() or {}).get("entry")
            if not entry or not isinstance(entry, dict):
                return None
            # Only reuse a MACHINE-stamped entry (human notes are not a substitute for the harness number).
            if entry.get("source") != "machine":
                return None
            # Must carry a real number + the original machine stamp to be a faithful reuse.
            if entry.get("value") is None or not entry.get("auditStampedAt"):
                return None
            return entry
        except Exception as e:  # any network/parse error -> miss -> full run (correctness-safe)
            print(f"  [lookup] miss (falling back to full run): {type(e).__name__}: {e}", flush=True)
            return None

    def _post(self, body: dict) -> None:
        if self.dry_run:
            print(f"  [dry-run] POST {self.url}\n    {json.dumps(body)[:400]}", flush=True)
            return
        if requests is None:
            raise RuntimeError("requests not available; cannot POST callback (use --dry-run to test).")
        if not self.secret:
            raise RuntimeError("CRON_SECRET unset; cannot POST callback (use --dry-run to test).")
        r = requests.post(
            self.url,
            headers={"Authorization": f"Bearer {self.secret}", "Content-Type": "application/json"},
            data=json.dumps(body),
            timeout=30,
        )
        if r.status_code >= 300:
            raise RuntimeError(f"callback {self.url} -> {r.status_code}: {r.text[:300]}")

    def progress(self, job_id: str, stage: str, message: str | None = None) -> None:
        body = {"jobId": job_id, "stage": stage}
        if message is not None:
            body["message"] = message
        print(f"  -> progress[{stage}] {message or ''}", flush=True)
        self._post(body)

    def verdict(self, job_id: str, verdict: dict) -> None:
        # The callback persists the stamped finding + appends a 'verdict' progress row + marks DONE.
        print(f"  -> VERDICT {verdict['kind']} "
              f"value={verdict['claim']['value']:+.6f} "
              f"ci={verdict['claim']['ci']} "
              f"audit={verdict['claim']['auditVerdict']} #{verdict['auditId']}", flush=True)
        self._post({"jobId": job_id, "verdict": verdict})


# --------------------------------------------------------------------------------------
# The run.
# --------------------------------------------------------------------------------------
def run_desk(job_id: str, question: str, dry_run: bool = False) -> dict:
    """Drive one job end to end. Returns the stamped verdict dict (or an {'error':...} dict).

    NEVER returns a verdict for an OUT_OF_SCOPE question or a failed assertion — those return an error
    dict and post an 'error' progress row.
    """
    env = load_env()
    cb = Callback(env["RESEARCH_APP_URL"], env["CRON_SECRET"], dry_run=dry_run)

    print(f"[run_desk] job={job_id}\n  question: {question!r}", flush=True)

    # ---- FRAME (deterministic; emits no number). None -> OUT_OF_SCOPE, honest error, no verdict.
    spec = H.frame(question)
    if spec is None:
        msg = ("OUT_OF_SCOPE: no supported research archetype matched this question. "
               "Supported now: daily dip-in-uptrend (buy oversold pullback above the 200-day) "
               "on SPY/QQQ/IWM. No verdict is fabricated for an unsupported question.")
        print(f"  {msg}", flush=True)
        cb.progress(job_id, "error", msg)
        return {"error": "OUT_OF_SCOPE", "message": msg}

    print(f"  framed -> archetype={spec.archetype} tickers={spec.tickers} params={spec.params}", flush=True)

    # ---- REUSE (skip recompute): the spec fingerprint == the auditId the harness stamps. If a prior
    # MACHINE verdict for this fingerprint is already in the shared catalog, the strategy was already
    # machine-verified — reuse its stamped number+CI+auditStampedAt instead of re-running the backtest.
    # Reuse is an OPTIMISATION: any lookup miss/error/timeout falls through to the normal full run below.
    fingerprint = spec.fingerprint()
    prior = cb.lookup(fingerprint)
    if prior is not None:
        stamped = prior.get("auditStampedAt")
        cb.progress(job_id, "honest_backtest",
                    f"reusing prior machine-verified result {fingerprint} (stamped {stamped}) — no re-run")
        verdict = _verdict_from_catalog_entry(prior)
        cb.verdict(job_id, verdict)
        cb.progress(job_id, "done")
        print("\n" + "=" * 92, flush=True)
        print(f"  REUSED VERDICT (no re-run): {verdict['kind']}", flush=True)
        print(f"    metric : {verdict['claim']['metric']}", flush=True)
        print(f"    value  : {verdict['claim']['value']}  ci={verdict['claim']['ci']}", flush=True)
        print(f"    audit  : {verdict['claim']['auditVerdict']}  stamped {verdict['claim']['auditStampedAt']} (ORIGINAL, preserved)", flush=True)
        print(f"    window : {verdict['evalWindow']}   auditId {verdict['auditId']}", flush=True)
        print(f"    source : prior MACHINE catalog entry {fingerprint} — number/stamp NOT re-fabricated", flush=True)
        print("=" * 92, flush=True)
        return verdict

    try:
        # ---- LEAKAGE AUDIT stage (run the falsification battery). We post the stage BEFORE running so
        # the user sees the leakage audit is happening; the audit needs the backtest result for the B&H
        # comparison, so we run the backtest first internally but stamp the stages in contract order.
        cb.progress(job_id, "leakage_audit",
                    f"running leakage gate + falsification battery on {spec.archetype} {list(spec.tickers)}")
        result = H.run_backtest(spec)            # HARD INVARIANTS assert here (no drops/lookahead/truncation)
        audit = H.run_audit(spec, result)
        cb.progress(job_id, "leakage_audit",
                    f"{audit.audit_verdict}: point-in-time signal, entry strictly D+1, "
                    f"no dropped trades, continuous {result.span[0]}->{result.span[1]}")

        # ---- HONEST BACKTEST stage
        cb.progress(job_id, "honest_backtest",
                    f"day-block backtest n={result.n_trades} trades over {result.span[0]}->{result.span[1]}; "
                    f"expectancy/trade with autocorr-honest block CI")

        # ---- DECIDE + STAMP (the number comes ONLY from here)
        kind, reason = H.decide_kind(result, audit)
        verdict = H.assemble_verdict(spec, result, audit, kind, reason)

        # ---- AUTO-ADD fields: archetype/title/summary make the callback upsert a 'machine' catalog row
        # for this verdict. PRESENTATION ONLY — they do NOT alter the number/CI/stamp, which still come
        # solely from assemble_verdict above (i.e. from the deterministic harness).
        verdict["archetype"] = spec.archetype
        verdict["title"] = _title_for(spec.archetype, kind)
        verdict["summary"] = _summary_for(kind, reason)

    except AssertionError as e:
        # An honesty invariant failed (dropped trade / lookahead / truncation). NEVER a verdict.
        msg = f"HONESTY-INVARIANT FAILURE (no verdict emitted): {e}"
        print(f"  !! {msg}", flush=True)
        cb.progress(job_id, "error", str(e)[:400])
        return {"error": "ASSERTION_FAILED", "message": msg}
    except Exception as e:  # pragma: no cover
        msg = f"worker error (no verdict emitted): {type(e).__name__}: {e}"
        print(f"  !! {msg}\n{traceback.format_exc()}", flush=True)
        cb.progress(job_id, "error", f"{type(e).__name__}: {e}"[:400])
        return {"error": "EXCEPTION", "message": msg}

    # ---- POST the stamped verdict, then close the stream.
    cb.verdict(job_id, verdict)
    cb.progress(job_id, "done")

    # Operator-visible summary
    print("\n" + "=" * 92, flush=True)
    print(f"  STAMPED VERDICT: {verdict['kind']}", flush=True)
    print(f"    metric : {verdict['claim']['metric']}", flush=True)
    print(f"    value  : {verdict['claim']['value']*100:+.4f}%  ci=[{verdict['claim']['ci'][0]*100:+.4f}%, {verdict['claim']['ci'][1]*100:+.4f}%]", flush=True)
    print(f"    audit  : {verdict['claim']['auditVerdict']}  stamped {verdict['claim']['auditStampedAt']}", flush=True)
    print(f"    window : {verdict['evalWindow']}   auditId {verdict['auditId']}", flush=True)
    print(f"    reason : {verdict['_meta']['reason']}", flush=True)
    print("=" * 92, flush=True)
    return verdict


def main():
    ap = argparse.ArgumentParser(description="Research-desk worker entrypoint (one job).")
    ap.add_argument("jobId")
    ap.add_argument("question")
    ap.add_argument("--dry-run", action="store_true", help="print the verdict; do not POST the callback")
    args = ap.parse_args()
    out = run_desk(args.jobId, args.question, dry_run=args.dry_run)
    # exit non-zero on error so the poller (and the operator) can see a failed job clearly
    sys.exit(0 if "error" not in out else 2)


if __name__ == "__main__":
    main()
