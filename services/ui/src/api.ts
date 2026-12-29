export type ApiEvent = { id?: string; type: string; data: Record<string, unknown> }

export type ApiUser = { id: string; email: string }
export type Session = { access_token: string; expires_in: number; user: ApiUser }

declare global {
  interface Window { __CONFIG__?: { API_BASE: string } }
}

export class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message); this.name = 'ApiError' }
}

function errorDetail(payload: unknown, status: number): string {
  const result = payload && typeof payload === 'object' ? payload as Record<string, unknown> : {}
  if (typeof result.detail === 'string') return result.detail
  if (Array.isArray(result.detail)) {
    const issues = result.detail.map((item: unknown) => {
      if (!item || typeof item !== 'object') return ''
      const issue = item as Record<string, unknown>
      const path = Array.isArray(issue.loc) ? issue.loc.filter(part => part !== 'body').map(String).join(' → ') : ''
      const label = path ? path.replace(/^./, letter => letter.toUpperCase()) + ': ' : ''
      return `${label}${String(issue.msg || 'Invalid value')}`
    }).filter(Boolean)
    if (issues.length) return issues.slice(0, 3).join('; ')
  }
  return status === 422 ? 'Please check the form fields and try again.' : `Request failed (${status})`
}

export function apiBase() { return (window.__CONFIG__?.API_BASE || '/api').replace(/\/$/, '') }
export function sessionToken() { return window.localStorage.getItem('gonogo-access-token') }
export function sessionUser(): ApiUser | null {
  try { const value = window.localStorage.getItem('gonogo-session-user'); return value ? JSON.parse(value) as ApiUser : null } catch { return null }
}
export function saveSession(session: Session) {
  window.localStorage.setItem('gonogo-access-token', session.access_token)
  window.localStorage.setItem('gonogo-session-user', JSON.stringify(session.user))
}
let scope = new AbortController()

export function resetRequests() {
  scope.abort()
  scope = new AbortController()
}

export function clearSession(expired = false) {
  resetRequests()
  window.localStorage.removeItem('gonogo-access-token')
  window.localStorage.removeItem('gonogo-session-user')
  window.dispatchEvent(new CustomEvent('session-ended', { detail: expired }))
}

export async function apiRequest<T>(path: string, options: { method?: string; body?: unknown; auth?: boolean; signal?: AbortSignal } = {}): Promise<T> {
  const headers = new Headers({ Accept: 'application/json' })
  if (options.body !== undefined) headers.set('Content-Type', 'application/json')
  if (options.auth !== false) {
    const token = sessionToken()
    if (token) headers.set('Authorization', `Bearer ${token}`)
  }
  const requestScope = scope
  const signal = options.signal ? AbortSignal.any([requestScope.signal, options.signal]) : requestScope.signal
  let response: Response
  try {
    response = await fetch(`${apiBase()}${path}`, { method: options.method || 'GET', headers, body: options.body === undefined ? undefined : JSON.stringify(options.body), signal })
  } catch {
    if (signal.aborted) throw new DOMException('Cancelled', 'AbortError')
    throw new ApiError('Cannot connect to the service right now. Please try again shortly.', 0)
  }
  const result = response.status === 204 ? null : await response.json().catch(() => ({})) as Record<string, unknown>
  if (signal.aborted) throw new DOMException('Cancelled', 'AbortError')
  if (!response.ok) {
    const detail = errorDetail(result, response.status)
    if (response.status === 401 && options.auth !== false && headers.get("Authorization") === `Bearer ${sessionToken()}`) clearSession(true)
    throw new ApiError(detail, response.status)
  }
  return result as T
}

export async function streamRunEvents(runId: string, onEvent: (event: ApiEvent) => void, signal?: AbortSignal, lastId?: string) {
  const headers = new Headers({ Accept: 'text/event-stream' })
  const token = sessionToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (lastId) headers.set('Last-Event-ID', lastId)
  const response = await fetch(`${apiBase()}/runs/${encodeURIComponent(runId)}/events`, { headers, signal })
  if (response.status === 401 && token === sessionToken() && !signal?.aborted) clearSession(true)
  if (!response.ok || !response.body) throw new ApiError(`Could not connect to live run (${response.status})`, response.status)
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    buffer = buffer.replaceAll('\r\n', '\n')
    const chunks = buffer.split('\n\n')
    buffer = chunks.pop() || ''
    for (const chunk of chunks) {
      const lines = chunk.split('\n')
      const event = lines.find(line => line.startsWith('event:'))?.slice(6).trim()
      const id = lines.find(line => line.startsWith('id:'))?.slice(3).trim()
      const data = lines.find(line => line.startsWith('data:'))?.slice(5).trim()
      if (event && data) {
        try { onEvent({ id, type: event, data: JSON.parse(data) as Record<string, unknown> }) } catch { /* Ignore malformed events and keep reading. */ }
        if (event === 'done') { await reader.cancel(); return }
      }
    }
  }
}
