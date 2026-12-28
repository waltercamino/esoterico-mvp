export type OrderStatus = 'draft' | 'pending_payment' | 'paid' | 'processing' | 'completed' | 'failed'

export interface Experience {
  id: string
  slug: string
  name: string
  description: string
  price: number
  currency: string
  input_type: string
}

export interface ExperienceSummary {
  slug: string
  name: string
  input_type: string
}

export interface CreateOrderResponse {
  order_id: string
  status: OrderStatus
  guest_id: string
}

export interface Order {
  id: string
  experience_id: string
  status: OrderStatus
  input_data: Record<string, unknown> | null
  result_text: string | null
  teaser_text: string | null
  ai_cost: number | null
  payment_id: string | null
}

export interface TeaserResponse {
  teaser: string
  experience?: ExperienceSummary
}

export interface PaymentPreferenceResponse {
  preference_id: string
  init_point: string
  payment_id: string
}

export interface ReadingResult {
  frase_impacto: string
  desarrollo_breve: string
  consejo_simbolico: string
  [key: string]: string
}

export interface ProcessOrderResponse {
  order_id: string
  status: OrderStatus
  result_text: string
  ai_cost: number | null
  result?: ReadingResult
  experience?: ExperienceSummary
}
