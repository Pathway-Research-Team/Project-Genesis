# [live-replication-analyst 2026-06-28] R13 forward-proof plan: start-the-clock blockers, pre-registered live gate, data-defect checklist
# Reason: both dollar leads (PW1 QQQ seller, XSP VRP) died Cycle 04; the raw directional extreme-bucket signal can ONLY be proven FORWARD on the live R13 ledger — this seat is the forward-proof clock.
# Revisit: when migrations 003+004 are confirmed applied to prod and the first live rows resolve (re-run reconciliation against MANIFEST Target-B baselines).

READ-ONLY/GENERATIVE. No ledger/resolution/serving code written. All numbers BACKTEST-labeled; ZERO live rows today (null-at-n=0).

## A. START-THE-CLOCK BLOCKERS (precise) + minimum-viable fix sequence (route to database/backend; I spec, do not build)

BLOCKER #1 — HARD (the clock-stopper): migration 004 NOT applied to prod (ARCHITECT_LOG.md:729 confirms "migration 004 NOT applied to Supabase ... IPv6-only ... confirmed").
  The live write path REQUIRES the 004 columns:
   - logLedgerSignal INSERT writes captured_hour (predictionsRepository.ts:407) and ON CONFLICT WHERE reads resolution_status (420-421)
   - findUnresolvedLedger filters resolutionStatus (447); getLiveWinRate OR-guards resolution_status (514)
  If 004 columns absent -> EVERY cron INSERT and every read throws -> 0 rows, permanently. Must also CONFIRM 003 applied (ledger columns + predictions_ledger_uq partial unique index; migration 003).
BLOCKER #2 — VERIFY (connection path): direct host db.<ref>.supabase.co is IPv6-only (ledger_db_check.mjs:6). Apply migration via an IPv4 path: Supabase SQL editor (browser; bypasses IPv6) OR the IPv4 pooler (aws-0-<region>.pooler.supabase.com). CONFIRM Vercel's DATABASE_URL is the IPv4 pooler, else the serverless cron itself cannot connect regardless of migration state.
BLOCKER #3 — VERIFY (not a clock-stopper): CRON_SECRET. If set, Vercel cron auto-sends Bearer and external callers are 401'd (correct). If UNSET, the write routes (log/route.ts:121-127, backfill/route.ts:129-135) are open/unauthenticated — clock still runs but write route exposed. Confirm it is set.

Fix sequence (none is this seat's to execute):
 1. database: apply 003+004 to prod via Supabase SQL editor (additive, sub-ms, ACCESS EXCLUSIVE catalog-only per 004 blast-radius note). Verify read-only: ledger_db_check.mjs from an IPv4 host -> expect "R13 columns: ALL", "predictions_ledger_uq: present".
 2. backend/architect: confirm DATABASE_URL=IPv4 pooler and CRON_SECRET set.
 3. backend/architect: redeploy the corrected repo MANIFEST.json to Render (see Finding F1) so /models LATE baseline = Target B.
 4. Existing crons (vercel.json: log "0 14-21 * * 1-5", backfill "15 21 * * 1-5") then accrue rows next market day. NO code change needed. Cron timing verified: both decision bars (10:00/14:00 ET) hit at minute-0 polls in EDT and EST; DEFECT-B upsert converges captured_hour onto them.

## B. PRE-REGISTERED LIVE-REPLICATION PLAN — raw-direction extreme-bucket gate (prob>=0.75 LONG / <=0.25 SHORT)

Baseline (reconcile against the HONEST de-leaked level, NOT leaky MANIFEST): MANIFEST early extreme accs (SPY .882/QQQ .897/IWM .864) are decision-bar-LEAKY ceilings (memory v6-gate-decisionbar-leak; honest early direction ~80.9%). LATE must reconcile against MANIFEST Target-B (close-vs-11am): SPY .844 / QQQ .812 / IWM .870 — NOT the /models served late .92-.93 (Target A). Eval window 2026-01-01..2026-06-10.
Effective-N (portfolio-risk-architect, ARCHITECT_LOG:1403 + charge): SPY/QQQ/IWM ~0.83 corr -> design effect ~1.4 -> ~2 independent units/day, NOT ~6 raw rows. effective-N = raw_resolved_N / 1.4. Judge at the DAY level.
 - DISPLAY gate (keep existing): LIVE_MIN_N=10 RAW resolved before any % (liveWinRate.ts:24,68-74). Below -> "building track record (N)", never a %.
 - FUNDABLE gate: effective-N >= 40 (raw ~56 resolved) AND day-block-bootstrap CI-low >= 0.70 at the ~0.80 point. (~10 months per ARCHITECT_LOG:760.)
 - DAY-LEVEL ABSOLUTE gate (per charge): per-day extreme-bucket acc >= 0.80; day-block CI-low >= 0.70; must hold on >= 2/3 tickers.
 - TOLERANCE band live-vs-backtest: target ~0.80 honest. ALERT if rolling effective-N>=20 live extreme-acc < 0.75. KILL if at effective-N>=40 the day-block CI-HIGH < 0.70 (optimistic bound misses the floor) OR point estimate < 0.70.
 - EDGE-DECAY tripwire: rolling 20-effective-N window extreme-acc < 0.70 for 2 consecutive non-overlapping windows -> route to inventor (re-examine) + edge-prosecutor (re-prosecute). Also fire if one session-day deviates > 2 day-block SE below the trailing mean.
 - POINT-IN-TIME/leakage: outcome = EOD adjusted close vs RAW reference (today_open early / price_11am late); generation never writes outcome (backfill-only, predictionsRepository.ts:373); resolve cannot clobber generation (420-421). Live entry is HONEST (10:00 poll sees data through 10:00 only) so live UNDERPERFORMING the leaky MANIFEST early ceiling is EXPECTED, not a KILL — reconcile to ~0.80.
 - PROVENANCE labels to preserve: "X% live (N)" vs "backtest <Target-B/de-leaked>"; never coalesce null to 0.5/0/NEUTRAL; LATE backtest label must read Target B not the served 0.93.

## C. DATA-QUALITY-AUDIT checklist (the live read depends on these)
 1. Polygon split-adjust: DEFECT-C fence in place — adjusted close vs raw reference, fail-closed split_skip (predictionLedger.ts:212-277; backfill:51-76). PASS (conditional on fence). Exposure if removed: silent realizedDirection sign-flip on rows unresolved across a split.
 2. Free-tier ~15min delay @ generation: serving reads v2/snapshot (polygon.py:200-214, delayed on free tier). today_open stable; price_11am = 11:00 hourly bar 'c' (predict_server.py:3225-3229). Reference may be ~15min stale vs backtest exact bar = TRAIN/SERVE-SKEW candidate. UNVERIFIED — CHECK once rows accrue: logged reference_price vs Polygon official bar at that ET stamp.
 3. Missing-bar/holiday: backfill close==null -> row stays pending, never corrupted (backfill:85-89). Half-days return a close. PASS (fail-safe). Minor: EST backfill (16:15 ET) may lag one day if Polygon EOD not final 15min post-close; next-day backfill catches it.
 4. VIXY-as-VIX (predict_server.py:2236-2245): DISPLAY-ONLY. NOT a traded intraday v6 feature — features.py (serving) and train_time_split.py contain NO vix; only the REJECTED swing model used VIX. Win-rate exposure = NONE. PASS. Caveat: unvalidated 10%/5% thresholds remain a DISPLAY-honesty issue only.
 5. All-3-same-direction shared-shock flag: NOT recorded today (PRA condition 2, ARCHITECT_LOG:1403). GAP. Route to database: derive at READ time from the 3 session-day rows (same predictedDirection) — no schema change needed. Needed as live ground truth for correlation-aware effective-N.

## F. BONUS FINDING (provenance integrity, this seat's lane)
F1 — /models serves LATE backtest baseline 0.93 (IWM) / 0.923 (QQQ) = Target A late; the ledger RESOLVES Target B late (referencePriceFor uses price_11am; backfill close-vs-11am). Repo MANIFEST late Target B = .844/.812/.870. The Render-served manifest is STALE/wrong-target vs the regenerated repo MANIFEST (metrics_regenerated_at 2026-06-17). The dashboard's backtest-vs-live label would compare DIFFERENT targets. Route to architect/backend: redeploy corrected MANIFEST to Render. (Confirms memory research-desk-cycle-01.)
