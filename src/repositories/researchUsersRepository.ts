/**
 * Research Users Repository
 * Handles all database operations for the research_users table (research desk Phase 0).
 *
 * research_users is the SERVER-TRUSTED identity for the research desk: the cookie-bound
 * userId is the principal that namespaces all of a user's jobs/findings. The displayName
 * is cosmetic (non-unique, editable) and is NEVER used as a key. Supabase is the source of
 * truth (mirrors the predictionsRepository ledger pattern, prisma singleton from src/lib/prisma).
 *
 * [database 2026-06-23] New research-desk identity repository (Phase 0, additive only).
 * Reason: the intake UI needs a real userId behind "what's your name?", not a spoofable string.
 * Revisit: when Phase 1 adds per-user findings query + the worker callback.
 */

import { prisma } from '@/lib/prisma'
import { ResearchUser } from '@prisma/client'

/** Inputs to mint/return a research user at onboarding time. */
export interface ResearchUserUpsertInput {
  displayName: string
}

/** Minimal identity shape returned to the API route after onboarding. */
export interface ResearchUserIdentity {
  id: string
  displayName: string
}

export class ResearchUsersRepository {
  /**
   * Mint and return a research user for the onboarding "what's your name?" prompt.
   *
   * PHASE 0 SEMANTICS: a fresh user is minted per onboarding (the display name is cosmetic
   * and non-unique, so there is no natural key to upsert against — the cookie-bound id IS the
   * identity). Returns just { id, displayName }; the API route sets the rd_uid cookie to id.
   */
  async upsertUser(input: ResearchUserUpsertInput): Promise<ResearchUserIdentity> {
    const created = await prisma.researchUser.create({
      data: { displayName: input.displayName },
      select: { id: true, displayName: true },
    })
    return created
  }

  /**
   * Fetch a user by id (the cookie principal). Returns null if the id is unknown/expired —
   * the layout treats null as "show onboarding".
   */
  async getUser(id: string): Promise<ResearchUser | null> {
    return await prisma.researchUser.findUnique({ where: { id } })
  }

  /**
   * Bump last_seen_at for a returning user (the @updatedAt column tracks the rolling session).
   * No-op-safe: a missing id is swallowed so a stale cookie never throws on touch.
   */
  async touchLastSeen(id: string): Promise<void> {
    try {
      await prisma.researchUser.update({
        where: { id },
        data: { lastSeenAt: new Date() },
      })
    } catch {
      // Unknown/expired id (e.g. stale cookie after a DB reset) — touch is best-effort.
    }
  }
}

export const researchUsersRepo = new ResearchUsersRepository()
