import { getRememberedOrder, isValidUuid } from './session'

export function getReturnOrderId(searchParams: URLSearchParams): string | null {
  const candidates: Array<string | null | undefined> = [
    searchParams.get('order_id'),
    searchParams.get('external_reference'),
    searchParams.get('orderId'),
    getRememberedOrder(),
  ]
  return candidates.find((value): value is string => isValidUuid(value)) ?? null
}
