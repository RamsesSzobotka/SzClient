import { config } from '../lib/config'

/** Emitted when a non-auth call returns 401, so the session can be cleared. */
export const UNAUTHORIZED_EVENT = 'szclient:unauthorized'

function getErrorDetail(payload: unknown): string | undefined {
  if (typeof payload !== 'object' || payload === null || !('detail' in payload)) {
    return undefined
  }

  const detail = payload.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (typeof item !== 'object' || item === null || !('msg' in item)) return null
        return typeof item.msg === 'string' ? item.msg : null
      })
      .filter((message): message is string => message !== null)
    if (messages.length > 0) return messages.join(' ')
  }
  return undefined
}

export class ApiError extends Error {
  readonly status: number

  constructor(
    status: number,
    message: string,
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export async function apiRequest(
  path: string,
  init: RequestInit = {},
): Promise<Response> {
  const headers = new Headers(init.headers)
  // FormData fija su propio Content-Type con el boundary; sólo el texto va como JSON.
  if (typeof init.body === 'string' && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  let response: Response
  try {
    response = await fetch(`${config.apiUrl.replace(/\/$/, '')}${path}`, {
      ...init,
      headers,
      credentials: 'include',
    })
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error('No se pudo conectar con el backend. Verifica que esté iniciado.', {
        cause: error,
      })
    }
    throw error
  }

  if (!response.ok) {
    // Auth calls handle their own 401 (bad credentials on login); skip the global reset there.
    if (response.status === 401 && !path.startsWith('/auth/')) {
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT))
    }

    const body = await response.text()
    let detail: string | undefined
    if (body) {
      try {
        detail = getErrorDetail(JSON.parse(body) as unknown)
      } catch (error) {
        if (!(error instanceof SyntaxError)) throw error
      }
    }
    throw new ApiError(
      response.status,
      detail ?? `La solicitud falló (HTTP ${response.status}).`,
    )
  }

  return response
}

export async function apiJson<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const response = await apiRequest(path, init)
  return (await response.json()) as T
}
