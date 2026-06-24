/**
 * Defensive JSON read for the research-desk client fetches.
 *
 * A failing API route can return an EMPTY body (an unhandled 500) or a non-JSON body (an HTML
 * error page). Calling `res.json()` directly on those throws the opaque
 * "Unexpected end of JSON input" — hiding the real status. This reads the body once as text and
 * parses it safely, so callers always get a usable object (with `error` populated when the body
 * wasn't JSON) plus the real `res.status` to report.
 */
export async function readResponseJson<T>(res: Response): Promise<Partial<T> & { error?: string }> {
  const text = await res.text()
  if (!text) return {}
  try {
    return JSON.parse(text) as Partial<T> & { error?: string }
  } catch {
    // Non-JSON body (e.g. a framework error page) — surface a trimmed snippet as the error.
    return { error: text.slice(0, 200) } as Partial<T> & { error?: string }
  }
}
