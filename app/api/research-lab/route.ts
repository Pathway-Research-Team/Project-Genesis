import { NextResponse } from 'next/server'
import { mkdir, readFile, readdir, stat, writeFile } from 'fs/promises'
import path from 'path'

export const dynamic = 'force-dynamic'
export const runtime = 'nodejs'

const LAB_ROOT = path.resolve('research-lab')
const MAX_FILE_BYTES = 250_000
const ALLOWED_EXTENSIONS = new Set(['.md', '.txt', '.json', '.csv', '.tsv'])

interface LabFile {
  path: string
  name: string
  directory: string
  size: number
  updatedAt: string
}

function jsonResponse(body: unknown, status = 200) {
  return NextResponse.json(body, { status })
}

async function verifyRecaptcha(token: unknown) {
  const secret = process.env.RECAPTCHA_SECRET_KEY

  if (!secret) {
    if (process.env.NODE_ENV === 'production') {
      throw new Error('RECAPTCHA_SECRET_KEY is required for hosted writes')
    }

    return
  }

  if (typeof token !== 'string' || token.length < 10) {
    throw new Error('reCAPTCHA token is required')
  }

  const response = await fetch('https://www.google.com/recaptcha/api/siteverify', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({
      secret,
      response: token,
    }),
  })
  const result = await response.json()

  if (!result.success) {
    throw new Error('reCAPTCHA verification failed')
  }
}

function resolveLabPath(inputPath: unknown) {
  const requestedPath = typeof inputPath === 'string' ? inputPath : ''
  const normalized = path.normalize(requestedPath.replaceAll('\\', '/')).replace(/^(\.\.(\/|\\|$))+/, '')

  if (!normalized || path.isAbsolute(normalized)) {
    throw new Error('Provide a relative research-lab file path')
  }

  const resolved = path.resolve(LAB_ROOT, normalized)
  const rootWithSep = `${LAB_ROOT}${path.sep}`

  if (resolved !== LAB_ROOT && !resolved.startsWith(rootWithSep)) {
    throw new Error('Path escapes research-lab')
  }

  const extension = path.extname(resolved).toLowerCase()
  if (!ALLOWED_EXTENSIONS.has(extension)) {
    throw new Error('Only text research artifacts can be read or written')
  }

  return { resolved, relativePath: path.relative(LAB_ROOT, resolved).replaceAll(path.sep, '/') }
}

async function listFiles(directory = LAB_ROOT): Promise<LabFile[]> {
  const entries = await readdir(directory, { withFileTypes: true })
  const files = await Promise.all(
    entries.map(async (entry) => {
      const fullPath = path.join(directory, entry.name)

      if (entry.isDirectory()) {
        return listFiles(fullPath)
      }

      if (!entry.isFile() || !ALLOWED_EXTENSIONS.has(path.extname(entry.name).toLowerCase())) {
        return []
      }

      const fileStat = await stat(fullPath)
      const relativePath = path.relative(LAB_ROOT, fullPath).replaceAll(path.sep, '/')

      return [
        {
          path: relativePath,
          name: entry.name,
          directory: path.dirname(relativePath) === '.' ? 'root' : path.dirname(relativePath),
          size: fileStat.size,
          updatedAt: fileStat.mtime.toISOString(),
        },
      ]
    })
  )

  return files.flat().sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
}

export async function GET(request: Request) {
  try {
    const url = new URL(request.url)
    const requestedPath = url.searchParams.get('path')

    if (!requestedPath) {
      const files = await listFiles()
      return jsonResponse({ root: 'research-lab', files })
    }

    const { resolved, relativePath } = resolveLabPath(requestedPath)
    const fileStat = await stat(resolved)

    if (!fileStat.isFile()) {
      return jsonResponse({ error: 'Path is not a file' }, 400)
    }

    if (fileStat.size > MAX_FILE_BYTES) {
      return jsonResponse({ error: 'File is too large for the research console' }, 413)
    }

    const content = await readFile(resolved, 'utf8')

    return jsonResponse({
      path: relativePath,
      content,
      size: fileStat.size,
      updatedAt: fileStat.mtime.toISOString(),
    })
  } catch (error) {
    return jsonResponse(
      { error: error instanceof Error ? error.message : 'Unable to read research-lab' },
      400
    )
  }
}

export async function POST(request: Request) {
  try {
    const body = await request.json()
    await verifyRecaptcha(body.recaptchaToken)

    const { resolved, relativePath } = resolveLabPath(body.path)
    const content = typeof body.content === 'string' ? body.content : ''

    if (Buffer.byteLength(content, 'utf8') > MAX_FILE_BYTES) {
      return jsonResponse({ error: 'Content is too large for a research artifact' }, 413)
    }

    await mkdir(path.dirname(resolved), { recursive: true })
    await writeFile(resolved, content, 'utf8')
    const fileStat = await stat(resolved)

    return jsonResponse({
      ok: true,
      path: relativePath,
      size: fileStat.size,
      updatedAt: fileStat.mtime.toISOString(),
    })
  } catch (error) {
    return jsonResponse(
      { error: error instanceof Error ? error.message : 'Unable to write research-lab' },
      400
    )
  }
}
