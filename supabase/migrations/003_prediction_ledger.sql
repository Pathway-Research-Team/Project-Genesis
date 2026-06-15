-- Migration 003: Live Prediction Ledger (council fix R13)
-- Date: 2026-06-14
-- Author: database seat
--
-- WHY: Predictions were served live (Render) but never recorded, so no win-rate
--      claim is provable. This extends the existing `predictions` table into a live,
--      time-stamped ledger of EXTREME-BUCKET signals (prob >= 0.75 or <= 0.25):
--      the prediction is logged at GENERATION time and the outcome is BACKFILLED
--      after close. We extend rather than add a new table because `predictions`
--      is otherwise empty/unused and the legacy columns + repository methods stay intact.
--
-- BLAST RADIUS: additive only. New columns are NULLABLE (legacy rows unaffected).
--   - ADD COLUMN with a CONSTANT default (`source`) is metadata-only on PostgreSQL 11+
--     (no full table rewrite). Each ADD COLUMN briefly takes ACCESS EXCLUSIVE but
--     completes in milliseconds at any row count because no data is rewritten.
--   - Index builds below lock the table for the build duration. At the expected row
--     count (~0 today, growing ~9 rows/trading day = 3 tickers x {early,late}) this is
--     instant. If ever run against a large table, replace CREATE INDEX with
--     CREATE INDEX CONCURRENTLY (cannot run inside a transaction block).
--
-- IDEMPOTENCY: the partial UNIQUE index `predictions_ledger_uq` enforces one live
--   ledger row per (ticker, session, trading_day). Re-running the log route within a
--   session is a no-op (ON CONFLICT DO NOTHING / upsert). It is PARTIAL (WHERE source='live')
--   so it never collides with legacy backtest rows.

-- ============================ FORWARD ============================

-- 1. Provenance / signal-classification columns (written at generation time).
ALTER TABLE predictions ADD COLUMN IF NOT EXISTS source          VARCHAR(20) DEFAULT 'backtest';
ALTER TABLE predictions ADD COLUMN IF NOT EXISTS session         VARCHAR(10);
ALTER TABLE predictions ADD COLUMN IF NOT EXISTS trading_day     DATE;
ALTER TABLE predictions ADD COLUMN IF NOT EXISTS probability     DECIMAL(6, 4);
ALTER TABLE predictions ADD COLUMN IF NOT EXISTS bucket          VARCHAR(20);
ALTER TABLE predictions ADD COLUMN IF NOT EXISTS reference_price DECIMAL(12, 4);
ALTER TABLE predictions ADD COLUMN IF NOT EXISTS model_sha256    VARCHAR(64);

-- 2. Outcome columns (BACKFILLED after close — never written with the generation row).
ALTER TABLE predictions ADD COLUMN IF NOT EXISTS resolved_price  DECIMAL(12, 4);
ALTER TABLE predictions ADD COLUMN IF NOT EXISTS correct         BOOLEAN;
ALTER TABLE predictions ADD COLUMN IF NOT EXISTS generated_at    TIMESTAMPTZ;
ALTER TABLE predictions ADD COLUMN IF NOT EXISTS resolved_at     TIMESTAMPTZ;

-- 3. Idempotency: one LIVE ledger row per (ticker, session, trading_day).
--    Partial so it never touches legacy backtest rows (source <> 'live').
CREATE UNIQUE INDEX IF NOT EXISTS predictions_ledger_uq
  ON predictions (ticker, session, trading_day)
  WHERE source = 'live';

-- 4. Read-path indexes for the winrate/backfill queries.
--    Backfill scans live unresolved rows; winrate scans live resolved rows.
CREATE INDEX IF NOT EXISTS idx_predictions_source_resolved
  ON predictions (source, resolved_at);
CREATE INDEX IF NOT EXISTS idx_predictions_ticker_session_day
  ON predictions (ticker, session, trading_day);

COMMENT ON COLUMN predictions.source          IS 'backtest (legacy) | live (R13 ledger row)';
COMMENT ON COLUMN predictions.session         IS 'early | late — intraday session the signal was served in';
COMMENT ON COLUMN predictions.trading_day     IS 'ET trading date the signal applies to (ledger idempotency key)';
COMMENT ON COLUMN predictions.probability     IS 'Active model probability 0-1 at generation';
COMMENT ON COLUMN predictions.reference_price IS 'Price the outcome is measured against (today_open early / price_11am late)';
COMMENT ON COLUMN predictions.model_sha256    IS 'Serving model provenance (sha256 from /models)';
COMMENT ON COLUMN predictions.correct         IS 'Realized direction == predicted direction (backfilled at close)';

-- ============================ ROLLBACK ============================
-- Run this block to fully revert migration 003. Drops only R13 additions; legacy
-- columns and rows are untouched. (Live ledger data, if any, is lost — export first.)
--
-- DROP INDEX IF EXISTS predictions_ledger_uq;
-- DROP INDEX IF EXISTS idx_predictions_source_resolved;
-- DROP INDEX IF EXISTS idx_predictions_ticker_session_day;
-- ALTER TABLE predictions DROP COLUMN IF EXISTS resolved_at;
-- ALTER TABLE predictions DROP COLUMN IF EXISTS generated_at;
-- ALTER TABLE predictions DROP COLUMN IF EXISTS correct;
-- ALTER TABLE predictions DROP COLUMN IF EXISTS resolved_price;
-- ALTER TABLE predictions DROP COLUMN IF EXISTS model_sha256;
-- ALTER TABLE predictions DROP COLUMN IF EXISTS reference_price;
-- ALTER TABLE predictions DROP COLUMN IF EXISTS bucket;
-- ALTER TABLE predictions DROP COLUMN IF EXISTS probability;
-- ALTER TABLE predictions DROP COLUMN IF EXISTS trading_day;
-- ALTER TABLE predictions DROP COLUMN IF EXISTS session;
-- ALTER TABLE predictions DROP COLUMN IF EXISTS source;
