-- Migration 004: Ledger fences — DEFECT C (split-basis) + DEFECT B (decision-bar) (council R13.1)
-- Date: 2026-06-16
-- Author: database seat
--
-- DEFECT C — split-basis mismatch:
-- WHY: The live ledger stores reference_price RAW (serving snapshot day.o / 11am bar,
--      ml/server/data/polygon.py:211) but resolves it against an ADJUSTED close
--      (Polygon open-close adjusted=true, src/lib/predictionLedger.ts fetchPolygonClose).
--      Same-trading-day rows share an adjustment basis and are safe. A row that stays
--      UNRESOLVED across an ETF split (backfill resolves "today + any prior") would get a
--      split-rescaled close compared against a raw reference -> realized_direction sign
--      flips SILENTLY with no code error, corrupting that bucket's live win-rate.
--
--      This adds a terminal status so the backfill path can FAIL CLOSED: when a split is
--      detected (or split state cannot be determined) between the reference date and the
--      resolution date, the row is marked 'split_skip' and `correct` is left NULL, so it is
--      excluded from getLiveWinRate (which requires correct IS NOT NULL). No corrupted label
--      is ever written. Clean resolutions are marked 'resolved'.
--
-- DEFECT B — capture-bar / live-vs-backtest parity:
-- WHY: the hourly log cron (ET 10:00-17:00) fires several times per session, and the previous
--      ON CONFLICT (ticker, session, trading_day) DO NOTHING froze the FIRST extreme poll. But
--      the MANIFEST backtest scores exactly ONE decision per (day, session) at the canonical
--      decision bar (promote_models.py:78 DECISION_HOURS = early 10:00, late 14:00 ET). Logging
--      the first poll manufactured a live-vs-backtest divergence unrelated to model quality.
--      captured_hour records which poll's probability/reference is stored; the repository upsert
--      (logLedgerSignal) now keeps the poll CLOSEST to the decision hour (ON CONFLICT DO UPDATE
--      gated on decision-hour distance, never overwriting a resolved row).
--
-- BLAST RADIUS: additive only. Two NULLABLE columns, no default backfill, no data rewrite.
--   ADD COLUMN with no default is metadata-only on PostgreSQL 11+ (brief ACCESS EXCLUSIVE,
--   completes in milliseconds at any row count). The partial index below is built on a
--   table of ~0 live rows today (~9 rows/trading day); instant. If ever run against a large
--   table, use CREATE INDEX CONCURRENTLY (cannot run inside a transaction block).
--
-- LOCKING: each ADD COLUMN -> ACCESS EXCLUSIVE for sub-millisecond (catalog-only, no rewrite).
--          CREATE INDEX (plain) -> SHARE lock for the build; instant at current row counts.
--
-- COMPAT: existing resolved rows have resolution_status = NULL and captured_hour = NULL.
--   getLiveWinRate counts resolved rows where resolution_status IN ('resolved', NULL), so legacy
--   resolved rows keep counting; the upsert treats captured_hour IS NULL as "infinitely far" so
--   the first post-migration poll always populates it. No NULL backfill is required.

-- ============================ FORWARD ============================

-- DEFECT C: terminal status of a resolution attempt.
--   NULL         -> unresolved (eligible for backfill)
--   'resolved'   -> clean outcome written (correct is set)
--   'split_skip' -> split-basis mismatch; fail closed; correct left NULL; excluded from win rate
ALTER TABLE predictions ADD COLUMN IF NOT EXISTS resolution_status VARCHAR(20);

COMMENT ON COLUMN predictions.resolution_status IS
  'Resolution outcome class: NULL=unresolved | resolved=clean | split_skip=DEFECT C fail-closed (split between raw reference and adjusted close)';

-- DEFECT B: ET hour of the poll whose probability/reference this row holds. The upsert keeps the
-- poll closest to the canonical decision bar (early 10:00 / late 14:00) for live-vs-backtest parity.
ALTER TABLE predictions ADD COLUMN IF NOT EXISTS captured_hour INTEGER;

COMMENT ON COLUMN predictions.captured_hour IS
  'ET hour of the poll captured into this ledger row; row is converged onto the MANIFEST decision bar (early=10, late=14)';

-- Read-path: the backfill scans unresolved live rows; let it skip rows already terminal
-- (resolved or split_skip) without re-fetching Polygon. Partial index on the live ledger only.
CREATE INDEX IF NOT EXISTS idx_predictions_live_resolution_status
  ON predictions (resolution_status)
  WHERE source = 'live';

-- ============================ ROLLBACK ============================
-- Run this block to revert migration 004. Additive-only, so rollback is clean; any
-- 'split_skip' classifications and captured_hour values are lost.
--
-- DROP INDEX IF EXISTS idx_predictions_live_resolution_status;
-- ALTER TABLE predictions DROP COLUMN IF EXISTS captured_hour;
-- ALTER TABLE predictions DROP COLUMN IF EXISTS resolution_status;
