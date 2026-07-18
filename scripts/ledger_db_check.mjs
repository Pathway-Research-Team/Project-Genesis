/**
 * Live Prediction Ledger — DB smoke check (council fix R13)
 *
 * Read-only checks + ONE clearly-marked test row that is DELETED at the end.
 * Run from an environment that can REACH the production Supabase DB (the agent
 * sandbox could not resolve db.<ref>.supabase.co — IPv6-only direct host).
 *
 *   node scripts/ledger_db_check.mjs           # read-only (default)
 *   node scripts/ledger_db_check.mjs --write   # also insert + delete ONE test row
 *
 * Loads DATABASE_URL from .vercel/.env.production.local (never printed).
 * IMPORTANT: run AFTER applying supabase/migrations/003_prediction_ledger.sql.
 */
import { PrismaClient } from '@prisma/client'
import fs from 'fs'
import { config as loadDotenv } from 'dotenv'

const DO_WRITE = process.argv.includes('--write')

// Load env without printing secrets. Prefer .vercel/.env.production.local (the production DSN);
// fall back to .env for local runs. Neither source overrides an already-set var.
if (fs.existsSync('.vercel/.env.production.local')) {
  const env = fs.readFileSync('.vercel/.env.production.local', 'utf8')
  for (const line of env.split('\n')) {
    const m = line.match(/^([A-Z0-9_]+)="?(.*?)"?$/)
    if (m && !process.env[m[1]]) process.env[m[1]] = m[2]
  }
}
loadDotenv() // fill any remaining vars from .env
if (!process.env.DATABASE_URL) {
  console.error('NO DATABASE_URL (checked .vercel/.env.production.local and .env)')
  process.exit(1)
}

const prisma = new PrismaClient()
const TEST_TICKER = 'ZZZTEST'

try {
  // 1. Connectivity
  const ping = await prisma.$queryRaw`SELECT 1 as ok`
  console.log('1. connectivity:', ping[0].ok === 1 ? 'OK' : 'FAIL')

  // 2. Table + R13 columns present
  const cols = await prisma.$queryRaw`
    SELECT column_name FROM information_schema.columns
    WHERE table_name = 'predictions' ORDER BY ordinal_position`
  const names = cols.map((c) => c.column_name)
  console.log('2. predictions table exists:', names.length > 0)
  const required = ['source', 'session', 'trading_day', 'probability', 'reference_price',
    'model_sha256', 'resolved_price', 'correct', 'generated_at', 'resolved_at']
  const missing = required.filter((r) => !names.includes(r))
  console.log('   R13 columns present:', missing.length === 0 ? 'ALL' : `MISSING ${missing.join(',')}`)

  // 3. Partial unique index present
  const idx = await prisma.$queryRaw`
    SELECT indexname FROM pg_indexes
    WHERE tablename = 'predictions' AND indexname = 'predictions_ledger_uq'`
  console.log('3. predictions_ledger_uq index:', idx.length === 1 ? 'present' : 'MISSING (run migration 003)')

  // 4. Row counts (read-only)
  const total = await prisma.prediction.count()
  const live = await prisma.prediction.count({ where: { source: 'live' } })
  console.log('4. rows total:', total, '| live ledger rows:', live)

  if (!DO_WRITE) {
    console.log('\n(read-only mode — pass --write to test a single insert/delete)')
  } else {
    // 5. ONE clearly-marked test row via the repository path.
    const { predictionsRepo } = await import('../src/repositories/predictionsRepository.ts')
    const tradingDay = new Date(Date.UTC(2099, 0, 1)) // far-future, unmistakable
    const ins = await predictionsRepo.logLedgerSignal({
      ticker: TEST_TICKER, timeframe: 'intraday', session: 'late',
      tradingDay, predictedDirection: 'LONG', probability: 0.91,
      bucket: 'very_strong_bull', referencePrice: 100.0,
      modelName: 'zzztest_intraday_v6', modelSha256: 'TEST', generatedAt: new Date(),
      capturedHour: 14, decisionHour: 14, // DEFECT B: poll on the canonical late decision bar
    })
    console.log('5. test insert rows affected:', ins, ins === 1 ? '(OK)' : '')

    // DEFECT B: a same-hour (or no-closer) re-run must be a no-op; a CLOSER poll would replace.
    const ins2 = await predictionsRepo.logLedgerSignal({
      ticker: TEST_TICKER, timeframe: 'intraday', session: 'late',
      tradingDay, predictedDirection: 'LONG', probability: 0.91,
      bucket: 'very_strong_bull', referencePrice: 100.0,
      modelName: 'zzztest_intraday_v6', modelSha256: 'TEST', generatedAt: new Date(),
      capturedHour: 14, decisionHour: 14,
    })
    console.log('   idempotent re-run rows affected:', ins2, ins2 === 0 ? '(OK — no duplicate)' : '(FAIL)')

    // 6. Resolve it (backfill path), then read winrate
    const unresolved = await predictionsRepo.findUnresolvedLedger(tradingDay)
    if (unresolved.length) {
      await predictionsRepo.resolveLedgerOutcome(unresolved[0].id, {
        resolvedPrice: 105.0, actualDirection: 'LONG', resolvedAt: new Date(),
      })
      console.log('6. resolve OK, correct should be true')
    }

    // 7. CLEANUP — delete the test row(s)
    const del = await prisma.prediction.deleteMany({ where: { ticker: TEST_TICKER } })
    console.log('7. cleanup deleted rows:', del.count)
    const leftover = await prisma.prediction.count({ where: { ticker: TEST_TICKER } })
    console.log('   leftover test rows:', leftover, leftover === 0 ? '(CLEAN)' : '(NOT CLEAN!)')
  }
} catch (e) {
  console.error('ERROR:', e.message)
  // best-effort cleanup if a write test failed mid-way
  try { await prisma.prediction.deleteMany({ where: { ticker: TEST_TICKER } }) } catch {}
  process.exitCode = 1
} finally {
  await prisma.$disconnect()
}
