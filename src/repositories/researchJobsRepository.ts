/**
 * Research Jobs Repository
 * Handles all database operations for the research_jobs table (research desk Phase 0).
 *
 * research_jobs is the intake job queue. PHASE 0 writes ONLY status='QUEUED' rows carrying
 * the user's question + a STATIC intake `plan` text — no verdict, number, or outcome is ever
 * written here (mirrors the R13 ledger discipline in predictionsRepository: generation-time
 * writes never carry an outcome). RUNNING/DONE/ERROR are reserved for the Phase 3+ worker.
 * Supabase is the source of truth; prisma singleton from src/lib/prisma.
 *
 * [database 2026-06-23] New research-desk job-queue repository (Phase 0, additive only).
 * Reason: POST /api/research/chat must enqueue a durable QUEUED row, not call generateText().
 * Revisit: when Phase 1 adds the worker callback + status transitions + verdict findings.
 */

import { prisma } from '@/lib/prisma'

/** Inputs to enqueue an intake job at GENERATION time (Phase 0: always status QUEUED). */
export interface ResearchJobCreateInput {
  userId: string
  question: string
  plan?: string | null // static intake plan text (null/omitted is allowed)
}

/** What POST /api/research/chat returns to the client after enqueue. */
export interface ResearchJobCreated {
  id: string
  status: string // 'QUEUED' in Phase 0
  createdAt: Date
}

/** A row in the per-user thread / findings list (newest-first). */
export interface ResearchJobSummary {
  id: string
  question: string
  status: string
  plan: string | null
  createdAt: Date
}

export class ResearchJobsRepository {
  /**
   * Enqueue an intake job. PHASE 0: status defaults to 'QUEUED' (schema default); the worker
   * that would move it to RUNNING/DONE/ERROR does not exist yet, so this write is intake-only.
   * Returns { id, status, createdAt } for the chat route to hand back as the jobId.
   */
  async createJob(input: ResearchJobCreateInput): Promise<ResearchJobCreated> {
    return await prisma.researchJob.create({
      data: {
        userId: input.userId,
        question: input.question,
        plan: input.plan ?? null,
        // status omitted -> DB default 'QUEUED' (Phase 0 never writes any other value)
      },
      select: { id: true, status: true, createdAt: true },
    })
  }

  /**
   * List a user's jobs newest-first for the left-rail thread list / Findings view.
   * Server-namespaced: the caller passes the cookie-trusted userId, never a query param.
   * Uses the (user_id, created_at DESC) index.
   */
  async listJobsByUser(userId: string): Promise<ResearchJobSummary[]> {
    return await prisma.researchJob.findMany({
      where: { userId },
      orderBy: { createdAt: 'desc' },
      select: {
        id: true,
        question: true,
        status: true,
        plan: true,
        createdAt: true,
      },
    })
  }

  /**
   * Fetch a single job by id. Returns null if unknown. (Authorization — that the job belongs
   * to the requesting user — is the API route's concern, enforced against the cookie userId.)
   */
  async getJob(id: string): Promise<ResearchJobSummary | null> {
    return await prisma.researchJob.findUnique({
      where: { id },
      select: {
        id: true,
        question: true,
        status: true,
        plan: true,
        createdAt: true,
      },
    })
  }
}

export const researchJobsRepo = new ResearchJobsRepository()
