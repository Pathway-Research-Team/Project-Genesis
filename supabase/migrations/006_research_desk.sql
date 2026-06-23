-- Migration 006: Research Desk — Phase 0 DATA LAYER (intake-only)
-- Date: 2026-06-23
-- Author: database seat
--
-- WHY: The user-facing research desk needs durable, per-user state to replace the
--      current facade (one generateText() writing to Vercel's ephemeral FS). Phase 0
--      of docs/OFFICIAL/research_desk/02_ARCHITECTURE.md + 03_FRONTEND_INTEGRATION.md
--      requires exactly TWO tables — no execution, no verdicts, no numbers:
--        research_users — server-trusted identity (the cookie-bound userId; the display
--                         name is cosmetic/non-unique). Findings are namespaced to this id,
--                         never to a spoofable string.
--        research_jobs  — the intake job queue. Phase 0 INSERTs ONLY status='QUEUED' rows
--                         carrying the question + a STATIC intake `plan` text. No outcome,
--                         win-rate, or verdict is ever written here (mirrors the R13 ledger
--                         discipline: generation-time writes never carry an outcome). The
--                         RUNNING/DONE/ERROR statuses are reserved for the Phase 3+ worker.
--
--      research_progress / research_findings are Phase 1 and are DELIBERATELY NOT created
--      here. This migration is byte-for-byte consistent with the Prisma models ResearchUser
--      and ResearchJob in prisma/schema.prisma (same table/column names, types, defaults,
--      FK, index).
--
-- BLAST RADIUS: strictly additive. Two brand-new tables — no ALTER of any existing table,
--   no shared index, no shared constraint, nothing the V6 ledger / ingestion / ML pipeline
--   reads or writes is touched. Creating empty tables is a catalog-only operation
--   (sub-millisecond, brief ACCESS EXCLUSIVE on the new relations only). The index + FK
--   below build on empty tables -> instant at any future row count this product reaches.
--
-- LOCKING: each CREATE TABLE / CREATE INDEX -> brief catalog lock on the NEW relation only;
--   no rewrite, no scan of any existing table. The FK validation runs against an empty
--   research_users -> instant.
--
-- IDEMPOTENCY: IF NOT EXISTS on both tables and the index; re-running is a clean no-op.
--   research_jobs has no natural-key unique (a user may legitimately ask the same question
--   twice); idempotency of the API enqueue is the application's concern, not the schema's.

-- ============================ FORWARD ============================

-- Identity: the cookie-bound principal. display_name is cosmetic (non-unique, editable);
-- the id is the server-trusted namespace key for all of this user's jobs/findings.
CREATE TABLE IF NOT EXISTS research_users (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  display_name  VARCHAR(120) NOT NULL,
  created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
  last_seen_at  TIMESTAMPTZ  NOT NULL DEFAULT now()   -- bumped on each session touch (Prisma @updatedAt)
);

-- Intake job queue. Phase 0 inserts ONLY status='QUEUED' rows with a static intake `plan`.
-- No verdict / number / outcome column exists here by design — that is Phase 1+.
CREATE TABLE IF NOT EXISTS research_jobs (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     UUID         NOT NULL,
  question    TEXT         NOT NULL,
  status      VARCHAR(16)  NOT NULL DEFAULT 'QUEUED', -- QUEUED | RUNNING | DONE | ERROR (Phase 0 writes only QUEUED)
  plan        TEXT,                                   -- static intake plan text
  created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
  updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),    -- Prisma @updatedAt

  CONSTRAINT research_jobs_user_id_fkey
    FOREIGN KEY (user_id) REFERENCES research_users (id) ON DELETE CASCADE
);

-- Read-path: per-user thread / findings list, newest-first.
CREATE INDEX IF NOT EXISTS idx_research_jobs_user_id_created_at
  ON research_jobs (user_id, created_at DESC);

COMMENT ON TABLE  research_users               IS 'Research desk identity: cookie-bound userId; display_name is cosmetic/non-unique. Source of truth for per-user namespacing.';
COMMENT ON COLUMN research_users.display_name  IS 'Cosmetic, non-unique, editable name; NOT the principal (the id is).';
COMMENT ON COLUMN research_users.last_seen_at  IS 'Bumped on each session touch (Prisma @updatedAt).';
COMMENT ON TABLE  research_jobs                IS 'Research intake job queue. Phase 0 writes only status=QUEUED with a static plan; no verdict/number/outcome lives here (Phase 1+).';
COMMENT ON COLUMN research_jobs.status         IS 'QUEUED | RUNNING | DONE | ERROR — Phase 0 writes only QUEUED; the rest are reserved for the worker.';
COMMENT ON COLUMN research_jobs.plan           IS 'Static intake plan text returned to the user (INTAKE / NOT YET TESTED); never a quantitative claim.';

-- ============================ ROLLBACK ============================
-- Run this block to fully revert migration 006. Both tables are isolated, so rollback is
-- clean and touches nothing else. (Any research_users / research_jobs data is lost — export
-- first.) Drop the child (research_jobs) before the parent (research_users) due to the FK.
--
-- DROP INDEX IF EXISTS idx_research_jobs_user_id_created_at;
-- DROP TABLE IF EXISTS research_jobs;
-- DROP TABLE IF EXISTS research_users;
