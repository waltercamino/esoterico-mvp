import { API_BASE_URL } from './api'

export function orderImageUrl(orderId: string): string {
  return `${API_BASE_URL}/api/v1/orders/${encodeURIComponent(orderId)}/image`
}
