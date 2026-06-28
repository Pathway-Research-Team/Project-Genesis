-- Migration 005: Swing Signals — isolated live signal tracker
-- Date: 2026-06-16
-- Author: database seat
--
-- WHY: A new, ISOLATED live track-record for a daily SWING signal with a 10-day
--      BRACKET outcome (target / stop / time-out). Its resolution semantics differ
--      fundamentally from the R13 V6 prediction ledger (`predictions`), which resolves
--      a single same-day direction against one reference price. A swing signal fills at
--      T+1 and is then carried for up to `horizon_days`, exiting on whichever of
--      target / stop / time fires first. Folding two different resolution lifecycles into
--      one table would make both win-rate aggregations ambiguous, so this gets its OWN
--      table and never touches `predictions` or the V6 ledger in any way.
--
-- BLAST RADIUS: strictly additive. A brand-new table — no ALTER of any existing table,
--   no shared index, no shared constraint. Creating an empty table is a catalog-only
--   operation (sub-millisecond, brief ACCESS EXCLUSIVE on the new relation only). The
--   index builds below run on an empty table -> instant. Nothing the V6 ledger, ingestion,
--   or the ML pipeline reads or writes is modified.
--
-- IDEMPOTENCY: one swing signal per (ticker, rule_version, signal_date) — the natural key.
--   The generator re-running for the same prior-close date is a no-op (ON CONFLICT DO NOTHING
--   / upsert against swing_signals_uq). rule_version is part of the key so a future rule
--   revision can co-exist with the same ticker/date without collision.
--
-- LIFECYCLE (status):
--   pending_entry -> conditions fired on signal_date; awaiting the T+1 fill.
--   open          -> filled at entry_price on entry_date; bracket active.
--   resolved      -> exited (target | stop | time); net_return + correct written.
--   skipped       -> never filled (e.g. gap through bracket, no T+1 bar); terminal, no outcome.

-- ============================ FORWARD ============================

CREATE TABLE IF NOT EXISTS swing_signals (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  ticker        VARCHAR(10)  NOT NULL,
  rule_version  VARCHAR(30)  NOT NULL DEFAULT 'dip_uptrend_v1',
  signal_date   DATE         NOT NULL,                 -- prior-close date whose conditions fired

  -- Entry (set at T+1 fill; NULL until filled).
  entry_date    DATE,                                  -- T+1 fill date
  entry_price   DECIMAL(12, 4),
  atr           DECIMAL(12, 6),                        -- ATR at/for bracket sizing
  z20           DECIMAL(8, 4),                         -- audit: z-score at signal
  sma200        DECIMAL(12, 4),                        -- audit: trend filter level at signal
  target_price  DECIMAL(12, 4),
  stop_price    DECIMAL(12, 4),
  horizon_days  INTEGER      NOT NULL DEFAULT 10,

  -- Status / lifecycle.
  status        VARCHAR(16)  NOT NULL DEFAULT 'pending_entry', -- pending_entry|open|resolved|skipped

  -- Outcome (written at resolution; NULL until resolved).
  exit_date     DATE,
  exit_price    DECIMAL(12, 4),
  exit_reason   VARCHAR(10),                           -- target|stop|time
  net_return    DECIMAL(8, 5),
  correct       BOOLEAN,                               -- net_return > 0

  -- Provenance / bookkeeping.
  source        VARCHAR(16)  NOT NULL DEFAULT 'live',
  created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
  resolved_at   TIMESTAMPTZ
);

-- Idempotency: one swing signal per (ticker, rule_version, signal_date).
CREATE UNIQUE INDEX IF NOT EXISTS swing_signals_uq
  ON swing_signals (ticker, rule_version, signal_date);

-- Read-path: the resolver/generator scans by lifecycle state (pending_entry / open).
CREATE INDEX IF NOT EXISTS idx_swing_signals_status
  ON swing_signals (status);

-- Read-path: per-ticker history / win-rate-by-ticker queries.
CREATE INDEX IF NOT EXISTS idx_swing_signals_ticker_signal_date
  ON swing_signals (ticker, signal_date);

COMMENT ON TABLE  swing_signals              IS 'Isolated live tracker: daily swing signal with a 10-day bracket outcome (separate from the R13 V6 predictions ledger).';
COMMENT ON COLUMN swing_signals.signal_date  IS 'Prior-close date whose conditions fired (idempotency key with ticker, rule_version).';
COMMENT ON COLUMN swing_signals.entry_date   IS 'T+1 fill date (NULL until filled).';
COMMENT ON COLUMN swing_signals.horizon_days IS 'Bracket time-out in trading days (default 10).';
COMMENT ON COLUMN swing_signals.status       IS 'pending_entry | open | resolved | skipped';
COMMENT ON COLUMN swing_signals.exit_reason  IS 'target | stop | time — which bracket leg closed the trade';
COMMENT ON COLUMN swing_signals.net_return   IS 'Realized net return at exit (signed); correct = net_return > 0';
COMMENT ON COLUMN swing_signals.source       IS 'live (default) | backtest';

-- ============================ ROLLBACK ============================
-- Run this block to fully revert migration 005. The table is isolated, so rollback is
-- clean and touches nothing else. (Any swing-signal data is lost — export first.)
--
-- DROP INDEX IF EXISTS idx_swing_signals_ticker_signal_date;
-- DROP INDEX IF EXISTS idx_swing_signals_status;
-- DROP INDEX IF EXISTS swing_signals_uq;
-- DROP TABLE IF EXISTS swing_signals;
