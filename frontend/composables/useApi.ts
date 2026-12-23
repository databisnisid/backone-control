export interface ApiError extends Error {
  status: number
  code: string | null
}

function toApiError(err: unknown): ApiError {
  const out = new Error('request_failed') as ApiError
  out.status = 0
  out.code = null
  if (err instanceof Error && 'status' in err && typeof err.status === 'number') {
    out.status = err.status
    if ('code' in err && (typeof err.code === 'string' || err.code === null)) out.code = err.code
    out.message = err.message
    return out
  }
  if (err && typeof err === 'object') {
    if ('status' in err && typeof err.status === 'number') out.status = err.status
    else if ('statusCode' in err && typeof err.statusCode === 'number') out.status = err.statusCode
    if ('data' in err && err.data && typeof err.data === 'object' && 'error' in err.data && typeof err.data.error === 'string') {
      out.code = err.data.error
      out.message = err.data.error
      return out
    }
    if ('message' in err && typeof err.message === 'string') out.message = err.message
  }
  return out
}

export function useApi() {
  const config = useRuntimeConfig()
  const base = String(config.public.apiBase)
  let csrfToken: string | null = null

  async function fetchCsrf(): Promise<string | null> {
    if (csrfToken) return csrfToken
    const html = await $fetch<string>(`${base}/login/`, { credentials: 'include' })
    const m = html.match(/name="csrfmiddlewaretoken" value="([^"]+)"/)
    csrfToken = m ? m[1] : null
    return csrfToken
  }

  async function api<T = unknown>(path: string, opts: { method?: string; body?: Record<string, unknown> } = {}): Promise<T> {
    const method = opts.method || 'GET'
    const headers: Record<string, string> = {}
    if (opts.body !== undefined) headers['Content-Type'] = 'application/json'
    if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
      const token = await fetchCsrf()
      if (token) headers['X-CSRFToken'] = token
    }
    try {
      return await $fetch<T>(`${base}${path}`, {
        method,
        body: opts.body,
        headers,
        credentials: 'include',
      })
    } catch (e: unknown) {
      csrfToken = null
      throw toApiError(e)
    }
  }

  async function login(email: string, password: string) {
    await fetchCsrf()
    await api('/login/', { method: 'POST', body: { username: email, password } })
    csrfToken = null
  }

  return { api, login, base }
}
