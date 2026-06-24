-- Migration 008: Research Desk — SHARED CATALOG (team-wide "what's been tested")
-- Date: 2026-06-23
-- Author: database seat
--
-- WHY: Migrations 006/007 shipped the per-user research desk (identity + intake queue +
--      streamed progress + the one machine-stamped verdict per JOB). This migration adds a
--      single, team-wide, strategy-level store the whole desk shares:
--        research_catalog — a browsable "what's been tested" catalog that (a) the team reads
--                           in the UI Library and (b) the worker checks to REUSE a known
--                           result instead of re-running a test.
--
--      It holds TWO kinds of entries, split by `source`, and the HONESTY LAW governs the split:
--        source='machine'        — produced by the worker; carries the REAL audit stamp
--                                   (audit_verdict + audit_stamped_at). fingerprint == the
--                                   harness fingerprint (== the finding's audit_id). A machine
--                                   verdict.
--        source='human_audited'  — seeded from the operator's committed memos under
--                                   research-lab/{killed,survivors,watchlist}/. REFERENCE
--                                   KNOWLEDGE, never a machine verdict: audit_verdict /
--                                   audit_stamped_at are NULL, archetype='human_audited',
--                                   fingerprint='human:<slug>'. The UI renders these distinctly.
--
--      Unlike research_findings (audit columns NOT NULL — one stamped verdict per job), the
--      catalog's audit columns are NULLABLE precisely so human memos can live here WITHOUT a
--      machine stamp. The rule is enforced in the repository's upsert (a 'machine' source
--      REQUIRES the stamp and throws if missing; a 'human_audited' source forces it NULL), not
--      by a NOT NULL column — because both shapes are legal rows in this one table.
--
--      This migration is byte-for-byte consistent with the Prisma model ResearchCatalog in
--      prisma/schema.prisma (same table/column names, types, the UNIQUE on fingerprint, and the
--      (source, tested_on DESC) index).
--
-- BLAST RADIUS: strictly additive. ONE brand-new table — no ALTER of any existing table, no
--   shared index, no shared constraint, nothing the V6 ledger / ingestion / ML pipeline reads or
--   writes is touched. There is NO FK to research_jobs: the catalog is strategy-level and
--   team-wide, not per-job/per-user. Creating an empty table is a catalog-only operation
--   (sub-millisecond, brief ACCESS EXCLUSIVE on the NEW relation only). The index builds on an
--   empty table -> instant at any future row count this product reaches.
--
-- LOCKING: each CREATE TABLE / CREATE INDEX -> brief catalog lock on the NEW relation only; no
--   rewrite, no scan of any existing table. Expected row count for this product reaches: trivial
--   (a few dozen human memos + however many distinct harness fingerprints the worker resolves).
--
-- IDEMPOTENCY: IF NOT EXISTS on the table and the index; the UNIQUE on fingerprint is declared
--   inline in CREATE TABLE so it is created with (and only with) the table. Re-running is a clean
--   no-op. The seed (scripts/seed_research_catalog.mjs) upserts on fingerprint, so re-seeding is
--   also idempotent.

-- ============================ FORWARD ============================

-- Team-wide, strategy-level "what's been tested" catalog. TWO kinds of entries (source):
-- 'machine' carries the audit stamp; 'human_audited' is reference knowledge with a NULL stamp.
-- The repo's upsert enforces that split; the audit columns are NULLABLE here so human memos fit.
CREATE TABLE IF NOT EXISTS research_catalog (
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  fingerprint       VARCHAR(80)  NOT NULL UNIQUE,       -- machine: harness fingerprint (== audit_id); human: 'human:<slug>'
  source            VARCHAR(16)  NOT NULL,              -- 'machine' | 'human_audited'
  archetype         VARCHAR(64)  NOT NULL,              -- machine: archetype key; human: 'human_audited'
  title             TEXT         NOT NULL,
  kind              VARCHAR(16)  NOT NULL,              -- KILL | WATCHLIST | SURVIVOR | RETRACTED

  metric            VARCHAR(96),                        -- nullable
  value             DECIMAL(12,6),                      -- nullable (machine has it; human may not)
  ci_low            DECIMAL(12,6),                      -- nullable
  ci_high           DECIMAL(12,6),                      -- nullable

  -- Machine stamp — NULLABLE here (unlike research_findings): human_audited rows carry NO stamp.
  -- The repo's upsert enforces the law: 'machine' REQUIRES both; 'human_audited' forces both NULL.
  audit_verdict     VARCHAR(16),                        -- 'leakage_clean' | 'leakage_found' — machine only
  audit_stamped_at  TIMESTAMPTZ,                        -- machine only

  eval_window       VARCHAR(64),                        -- nullable
  summary           TEXT,                               -- one-line takeaway
  memo_path         TEXT,                               -- repo-relative path for human entries
  tested_on         DATE,                               -- nullable

  created_at        TIMESTAMPTZ  NOT NULL DEFAULT now(),
  updated_at        TIMESTAMPTZ  NOT NULL DEFAULT now() -- Prisma @updatedAt
);

-- Read-path: the Library list — filter by source, newest-first by tested_on.
CREATE INDEX IF NOT EXISTS idx_research_catalog_source_tested_on
  ON research_catalog (source, tested_on DESC);

COMMENT ON TABLE  research_catalog                  IS 'Team-wide, strategy-level "what''s been tested" catalog. Browsed in the UI Library; checked by the worker to reuse known results. Two kinds of entries split by source.';
COMMENT ON COLUMN research_catalog.fingerprint      IS 'Unique key. machine: the harness fingerprint (== the finding''s audit_id). human: ''human:<slug>''. Upsert target for both the worker and the memo seed.';
COMMENT ON COLUMN research_catalog.source           IS 'machine | human_audited. machine carries the real audit stamp; human_audited is reference knowledge with a NULL stamp (enforced in the repo upsert).';
COMMENT ON COLUMN research_catalog.archetype        IS 'machine: the archetype key; human: the literal ''human_audited''.';
COMMENT ON COLUMN research_catalog.kind             IS 'KILL | WATCHLIST | SURVIVOR | RETRACTED.';
COMMENT ON COLUMN research_catalog.audit_verdict    IS 'leakage_clean | leakage_found — MACHINE ONLY. NULL for human_audited memos: a human memo is never a machine verdict.';
COMMENT ON COLUMN research_catalog.audit_stamped_at IS 'MACHINE ONLY — proves the WORKER computed it. NULL for human_audited memos.';
COMMENT ON COLUMN research_catalog.value            IS 'The number, when present (machine always; human may not). Convert Decimal->number at the repo boundary.';
COMMENT ON COLUMN research_catalog.memo_path        IS 'Repo-relative path to the committed memo for a human_audited entry (NULL for machine entries).';

-- ============================ ROLLBACK ============================
-- Run this block to fully revert migration 008. The table is isolated — NO FK in or out, no
-- shared index — so rollback is clean and touches nothing else (migrations 006/007 and all
-- V6 ledger / ingestion / ML state are untouched). (Any research_catalog data is lost —
-- export first.)
--
-- DROP INDEX IF EXISTS idx_research_catalog_source_tested_on;
-- DROP TABLE IF EXISTS research_catalog;
