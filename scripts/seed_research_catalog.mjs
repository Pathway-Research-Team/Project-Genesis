/**
 * Seed the SHARED research catalog from the committed operator memos.
 *
 * Parses research-lab/{killed,survivors,watchlist}/*.md into 'human_audited' rows in
 * research_catalog. These are REFERENCE KNOWLEDGE, never machine verdicts: per the honesty law,
 * every seeded row is source='human_audited', archetype='human_audited', and value / ci /
 * audit_verdict / audit_stamped_at are NULL. The worker writes the OTHER kind ('machine', with the
 * real audit stamp) — this script never does.
 *
 * NOTE: research-lab/reports/ is DELIBERATELY excluded — those are documents (program write-ups),
 * not per-strategy verdicts.
 *
 *   node scripts/seed_research_catalog.mjs            # upsert all memos (idempotent)
 *   node scripts/seed_research_catalog.mjs --dry-run  # parse + print rows, write NOTHING
 *
 * Loads DATABASE_URL from .vercel/.env.production.local (never printed) and sanitizes the Prisma
 * pooler DSN (drops pgbouncer/connection_limit) so a one-shot direct connection is clean.
 * IMPORTANT: run AFTER applying supabase/migrations/008_research_catalog.sql.
 *
 * Idempotent: upserts on `fingerprint` ('human:<slug>'), so re-running updates in place.
 */
import { PrismaClient } from '@prisma/client'
import fs from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'
import { config as loadDotenv } from 'dotenv'

const DRY_RUN = process.argv.includes('--dry-run')

const __filename = fileURLToPath(import.meta.url)
const REPO_ROOT = path.resolve(path.dirname(__filename), '..')
const RESEARCH_LAB = path.join(REPO_ROOT, 'research-lab')

// dir -> base verdict kind. Per spec: killed->KILL, survivors->SURVIVOR, watchlist->WATCHLIST.
// A RETRACTED filename overrides to RETRACTED (handled in kindFor()).
const DIR_KIND = {
  killed: 'KILL',
  survivors: 'SURVIVOR',
  watchlist: 'WATCHLIST',
}

// --- Env (mirror scripts/ledger_db_check.mjs) ------------------------------------------------
function loadEnv() {
  // Prefer .vercel/.env.production.local (production DSN); fall back to .env for local runs.
  const envPath = path.join(REPO_ROOT, '.vercel', '.env.production.local')
  if (fs.existsSync(envPath)) {
    const env = fs.readFileSync(envPath, 'utf8')
    for (const line of env.split('\n')) {
      const m = line.match(/^([A-Z0-9_]+)="?(.*?)"?$/)
      if (m && !process.env[m[1]]) process.env[m[1]] = m[2]
    }
  }
  loadDotenv({ path: path.join(REPO_ROOT, '.env') }) // fill any remaining vars from .env
}

/** Strip pgbouncer/connection-pool params so a one-shot seed runs cleanly on a direct connection. */
function sanitizeDsn(dsn) {
  if (!dsn) return dsn
  try {
    const u = new URL(dsn)
    u.searchParams.delete('connection_limit')
    // KEEP ?pgbouncer=true — the reachable Supabase endpoint is the transaction-mode pooler
    // (:6543), and Prisma needs that flag there. NB: use toString(), NOT u.origin — URL.origin
    // is the string "null" for non-HTTP schemes like postgresql://.
    return u.toString()
  } catch {
    return dsn // best-effort; leave as-is if it doesn't parse
  }
}

// --- Memo parsing ----------------------------------------------------------------------------

/** 'YYYY-MM-DD' prefix from a filename, or null. */
function dateFromFilename(slug) {
  const m = slug.match(/(\d{4}-\d{2}-\d{2})/)
  return m ? m[1] : null
}

/** De-kebab the slug remainder after the date (drop a trailing KILLED/RETRACTED marker) into a title. */
function titleFromSlug(slug) {
  let rest = slug
    .replace(/^RETRACTED[_-]?/i, '')
    .replace(/\d{4}-\d{2}-\d{2}[_-]?/, '')
    .replace(/[_-]?(KILLED|RETRACTED|marginal)$/i, '')
  rest = rest.replace(/[-_]+/g, ' ').trim()
  // Title-case lightly: capitalize first letter of each word, leave known acronyms alone-ish.
  return rest
    .split(' ')
    .map((w) => (w.length ? w[0].toUpperCase() + w.slice(1) : w))
    .join(' ')
}

/** kind from dir + filename markers (RETRACTED in filename -> RETRACTED). */
function kindFor(dir, slug) {
  const upper = slug.toUpperCase()
  if (dir === 'survivors' && upper.startsWith('RETRACTED')) return 'RETRACTED'
  if (dir === 'watchlist' && upper.includes('RETRACTED')) return 'RETRACTED'
  return DIR_KIND[dir]
}

/** The memo's first '# ' heading text, or null. */
function firstHeading(lines) {
  for (const raw of lines) {
    const m = raw.match(/^#\s+(.*\S)\s*$/)
    if (m) return m[1].trim()
  }
  return null
}

/**
 * First substantive PROSE line: skip blank lines, any '#' heading, blockquote '>' chrome, table
 * rows, list bullets, and bold-only metadata lines (e.g. "**Date:** ...", "**Test-queue item #1.**").
 * Trimmed to ~240 chars.
 */
function firstProseLine(lines) {
  for (const raw of lines) {
    const line = raw.trim()
    if (!line) continue
    if (line.startsWith('#')) continue // heading
    if (line.startsWith('>')) continue // blockquote chrome
    if (line.startsWith('|')) continue // table row
    if (line.startsWith('- ') || line.startsWith('* ')) continue // list bullet
    // Bold-only metadata line: starts with '**' AND contains a colon early (Date:/Verdict:/Script:).
    if (/^\*\*[^*]+:\*\*/.test(line) || /^\*\*[^*]+\.\*\*/.test(line)) continue
    // Strip leading inline-bold so a prose line beginning with **word** still counts.
    const cleaned = line.replace(/\*\*/g, '').trim()
    if (!cleaned) continue
    return cleaned.length > 240 ? cleaned.slice(0, 237).trimEnd() + '...' : cleaned
  }
  return null
}

/** Parse one memo file into a human_audited catalog row (or null if it can't be dated). */
function parseMemo(dir, file) {
  const slug = file.replace(/\.md$/i, '')
  const testedOn = dateFromFilename(slug)
  if (!testedOn) return null // require a dated filename; otherwise skip (and warn)

  const repoRelPath = path.posix.join('research-lab', dir, file)
  const content = fs.readFileSync(path.join(RESEARCH_LAB, dir, file), 'utf8')
  const lines = content.split('\n')

  const heading = firstHeading(lines)
  const title = heading || titleFromSlug(slug)
  const summary = firstProseLine(lines)
  const kind = kindFor(dir, slug)

  return {
    fingerprint: `human:${slug}`,
    source: 'human_audited',
    archetype: 'human_audited',
    title,
    kind,
    metric: null,
    value: null,
    ciLow: null,
    ciHigh: null,
    auditVerdict: null, // human memo is NEVER machine-stamped
    auditStampedAt: null, // human memo is NEVER machine-stamped
    evalWindow: null,
    summary,
    memoPath: repoRelPath,
    testedOn, // 'YYYY-MM-DD'
  }
}

/** Collect rows from all three dirs (reports/ excluded by construction). */
function collectRows() {
  const rows = []
  const skipped = []
  for (const dir of Object.keys(DIR_KIND)) {
    const abs = path.join(RESEARCH_LAB, dir)
    if (!fs.existsSync(abs)) continue
    const files = fs.readdirSync(abs).filter((f) => f.toLowerCase().endsWith('.md'))
    for (const file of files.sort()) {
      const row = parseMemo(dir, file)
      if (row) rows.push(row)
      else skipped.push(path.posix.join(dir, file))
    }
  }
  return { rows, skipped }
}

// --- Main ------------------------------------------------------------------------------------
async function main() {
  const { rows, skipped } = collectRows()

  console.log(`Parsed ${rows.length} human_audited memo(s) from research-lab/{killed,survivors,watchlist}/`)
  for (const r of rows) {
    console.log(`  [${r.kind.padEnd(9)}] ${r.testedOn}  ${r.fingerprint}`)
    console.log(`             title:   ${r.title}`)
    if (r.summary) console.log(`             summary: ${r.summary.slice(0, 120)}${r.summary.length > 120 ? '…' : ''}`)
  }
  if (skipped.length) {
    console.log(`Skipped ${skipped.length} undated file(s): ${skipped.join(', ')}`)
  }

  if (DRY_RUN) {
    console.log('\n(--dry-run: parsed only, wrote NOTHING)')
    return
  }

  loadEnv()
  const dsn = sanitizeDsn(process.env.DATABASE_URL)
  if (!dsn) {
    console.error('NO DATABASE_URL (looked in .vercel/.env.production.local)')
    process.exit(1)
  }

  const prisma = new PrismaClient({ datasources: { db: { url: dsn } } })
  let inserted = 0
  let updated = 0
  try {
    for (const r of rows) {
      // Honesty law (defense-in-depth): a seeded row is ALWAYS human_audited with a NULL stamp.
      const data = {
        source: 'human_audited',
        archetype: 'human_audited',
        title: r.title,
        kind: r.kind,
        metric: null,
        value: null,
        ciLow: null,
        ciHigh: null,
        auditVerdict: null,
        auditStampedAt: null,
        evalWindow: null,
        summary: r.summary,
        memoPath: r.memoPath,
        testedOn: new Date(`${r.testedOn}T00:00:00.000Z`),
      }
      const existed = await prisma.researchCatalog.findUnique({
        where: { fingerprint: r.fingerprint },
        select: { id: true },
      })
      await prisma.researchCatalog.upsert({
        where: { fingerprint: r.fingerprint },
        create: { fingerprint: r.fingerprint, ...data },
        update: data,
      })
      if (existed) updated++
      else inserted++
    }
    console.log(`\nDone: ${inserted} inserted, ${updated} updated (total ${rows.length}).`)
  } catch (e) {
    console.error('ERROR:', e.message)
    process.exitCode = 1
  } finally {
    await prisma.$disconnect()
  }
}

main()
