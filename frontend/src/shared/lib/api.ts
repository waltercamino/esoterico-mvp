// Si VITE_API_URL está vacío se usan rutas relativas (/api/v1/...) y en desarrollo
// Vite las reenvía al backend mediante el proxy del servidor.
export const API_BASE_URL = (import.meta.env.VITE_API_URL || '').trim().replace(/\/+$/, '')

export class ApiError extends Error {
  readonly status: number
  readonly detail: string
  readonly rawDetail: unknown

  constructor(status: number, detail: string, rawDetail: unknown = null) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
    this.rawDetail = rawDetail
  }
}

function extractRawDetail(payload: unknown): unknown {
  if (typeof payload !== 'object' || payload === null || !('detail' in payload)) {
    return null
  }
  return (payload as { detail?: unknown }).detail
}

function extractErrorDetail(payload: unknown, fallback: string): string {
  const detail = extractRawDetail(payload)
  if (typeof detail === 'string') {
    return detail
  }

  if (typeof detail === 'object' && detail !== null && 'message' in detail) {
    const message = (detail as { message?: unknown }).message
    if (typeof message === 'string' && message.trim()) {
      return message
    }
  }

  if (Array.isArray(detail)) {
    const messages = detail.flatMap((item) => {
      if (typeof item === 'string') {
        return [item]
      }
      if (typeof item === 'object' && item !== null && 'msg' in item) {
        return [String((item as { msg: unknown }).msg)]
      }
      return []
    })
    if (messages.length > 0) {
      return messages.join('. ')
    }
  }

  return fallback
}

export async function apiRequest<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  const isFormData = typeof FormData !== 'undefined' && options.body instanceof FormData
  if (!isFormData && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}/api/v1${endpoint}`, {
      ...options,
      headers,
      credentials: options.credentials ?? 'include',
    })
  } catch {
    throw new ApiError(0, 'No pudimos conectar con el servidor. Revisa tu conexión e inténtalo nuevamente.')
  }

  if (!response.ok) {
    let payload: unknown = null
    try {
      payload = await response.json()
    } catch {
      payload = null
    }
    throw new ApiError(
      response.status,
      extractErrorDetail(payload, `No pudimos completar la solicitud (${response.status}).`),
      extractRawDetail(payload)
    )
  }

  if (response.status === 204) {
    return undefined as T
  }

  return (await response.json()) as T
}
