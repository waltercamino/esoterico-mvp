export type OrderStatus = 'draft' | 'pending_payment' | 'paid' | 'processing' | 'completed' | 'failed'

export interface Experience {
  id: string
  slug: string
  name: string
  description: string
  input_type: string
}

export interface ExperienceDetail extends Experience {
  price: number
  currency: string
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
  user_context?: string | null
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

export interface User {
  id: string
  email: string | null
  name: string | null
  avatar_url: string | null
  auth_provider: string | null
}

export interface AiAttempt {
  provider: string
  status: 'success' | 'failed' | 'skipped' | string
  seconds: number
  error?: string | null
}

export interface TeaserResponse {
  teaser: string
  price: number
  currency: string
  experience?: ExperienceSummary
  user_context?: string | null
  ai_provider?: string | null
  ai_attempts?: AiAttempt[]
  quality_warning?: boolean
  quality_message?: string | null
}

export interface PaymentPreferenceResponse {
  order_id_mp: string
  status: string
  mp_status?: string | null
  payment_id: string
}

export interface ReadingResult {
  frase_impacto: string
  desarrollo_breve: string
  consejo_simbolico: string
  line_descriptions?: PalmLineDescriptions | null
  lineas?: PalmLineDescriptions | null
  [key: string]: unknown
}

export interface NumerologyResults {
  life_path: number
  expression: number
  soul_urge: number
  personality: number
  master_numbers: number[]
  computed_at?: string
}

export type PalmLineKey = 'heart' | 'head' | 'life'

export type PalmLineDescriptions = Partial<Record<PalmLineKey, string | null>>

export interface PalmLinePoint {
  x: number
  y: number
}

export interface PalmLineAnalysis {
  detected: boolean
  confidence: number
  points: PalmLinePoint[]
  note?: string | null
}

export interface PalmVisualAnalysis {
  lines: Record<PalmLineKey, PalmLineAnalysis>
  quality: {
    sharpness: number
    lighting: number
    palm_visible: boolean
  }
  hand_shape: 'tierra' | 'aire' | 'fuego' | 'agua' | 'indeterminada'
}

export interface ProcessOrderResponse {
  order_id: string
  status: OrderStatus
  result_text: string
  ai_cost: number | null
  result?: ReadingResult
  experience?: ExperienceSummary
  numerology_results?: NumerologyResults | null
  visual_analysis?: PalmVisualAnalysis | null
  input_data?: Record<string, unknown> | null
  user_context?: string | null
  ai_provider?: string | null
  ai_attempts?: AiAttempt[]
}
