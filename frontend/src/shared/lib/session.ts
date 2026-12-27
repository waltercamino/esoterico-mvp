import type { ProcessOrderResponse } from '../types/api'

const RESULT_KEY_PREFIX = 'esoterico:result:'
const PENDING_ORDER_KEY = 'esoterico:pending-order'
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

export function isValidUuid(value: string | null | undefined): value is string {
  return typeof value === 'string' && UUID_PATTERN.test(value)
}

export function saveReadingToSession(orderId: string, payload: ProcessOrderResponse): void {
  try {
    sessionStorage.setItem(`${RESULT_KEY_PREFIX}${orderId}`, JSON.stringify(payload))
  } catch {
    return
  }
}

export function loadReadingFromSession(orderId: string): ProcessOrderResponse | null {
  try {
    const raw = sessionStorage.getItem(`${RESULT_KEY_PREFIX}${orderId}`)
    if (!raw) {
      return null
    }
    const parsed: unknown = JSON.parse(raw)
    if (typeof parsed !== 'object' || parsed === null) {
      return null
    }
    if (!('result' in parsed) && !('result_text' in parsed)) {
      return null
    }
    return parsed as ProcessOrderResponse
  } catch {
    return null
  }
}

export function rememberPendingOrder(orderId: string): void {
  try {
    sessionStorage.setItem(PENDING_ORDER_KEY, orderId)
  } catch {
    return
  }
}

export function getRememberedOrder(): string | null {
  try {
    const value = sessionStorage.getItem(PENDING_ORDER_KEY)
    return isValidUuid(value) ? value : null
  } catch {
    return null
  }
}

export function clearRememberedOrder(): void {
  try {
    sessionStorage.removeItem(PENDING_ORDER_KEY)
  } catch {
    return
  }
}
