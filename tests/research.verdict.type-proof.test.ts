import { describe, it } from 'node:test'
import type { Verdict } from '@/types/research'

/**
 * COMPILE-TIME PROOF of the honesty law (03_FRONTEND_INTEGRATION.md §2.3).
 *
 * `npx tsc --noEmit` is the actual assertion here: every `@ts-expect-error` below MUST sit over a
 * line that genuinely fails to type-check. If the honesty invariant were ever weakened (e.g. INTAKE
 * grew a number field, or the stamp became optional on a resolved arm), the error would disappear,
 * the `@ts-expect-error` would itself become an "unused suppression" error, and tsc would fail —
 * so this file breaks the build the moment a number could exist without a machine stamp.
 *
 * There is nothing to run at runtime; the `it()` bodies are empty. The proof is the types.
 */
describe('Verdict honesty law — compile-time invariants', () => {
  it('INTAKE cannot carry a number (no claim/value field exists on the INTAKE arm)', () => {
    // A valid INTAKE: question + plan text, and by construction NO number.
    const intake: Verdict = {
      kind: 'INTAKE',
      jobId: 'job-1',
      question: 'does the gap-fade edge survive?',
      plan: 'leakage audit then honest backtest',
      createdAt: '2026-06-23T00:00:00.000Z',
    }
    void intake

    // PROOF 1: attaching a number to INTAKE is a COMPILE error — the INTAKE arm has no `claim`
    // (and no `value`) field, so a number is unrepresentable on an unaudited finding.
    const intakeWithNumber: Verdict = {
      kind: 'INTAKE',
      jobId: 'job-1',
      question: 'does the gap-fade edge survive?',
      plan: 'leakage audit then honest backtest',
      createdAt: '2026-06-23T00:00:00.000Z',
      // @ts-expect-error — INTAKE has no `claim`: a number cannot be attached to an unaudited finding.
      claim: { metric: 'net win rate', value: 74, auditVerdict: 'leakage_clean', auditStampedAt: 'x' },
    }
    void intakeWithNumber
  })

  it('a resolved verdict cannot exist without its machine stamp', () => {
    // A valid SURVIVOR: a number FUSED to its REQUIRED machine stamp.
    const survivor: Verdict = {
      kind: 'SURVIVOR',
      jobId: 'job-2',
      claim: {
        metric: 'net win rate',
        value: 74,
        ci: [61, 84],
        auditVerdict: 'leakage_clean',
        auditStampedAt: '2026-06-23T00:00:00.000Z',
      },
      auditId: 'a3f10000',
      evalWindow: '2021-01→2025-12',
    }
    void survivor

    // PROOF 2: a resolved verdict whose Claim is missing the machine stamp (auditVerdict /
    // auditStampedAt) is a COMPILE error — the number and the stamp are the same object, so a
    // stampless number is unrepresentable.
    const survivorNoStamp: Verdict = {
      kind: 'SURVIVOR',
      jobId: 'job-2',
      // @ts-expect-error — Claim requires auditVerdict + auditStampedAt: a number without its stamp won't type-check.
      claim: { metric: 'net win rate', value: 74, ci: [61, 84] },
      auditId: 'a3f10000',
      evalWindow: '2021-01→2025-12',
    }
    void survivorNoStamp
  })
})
