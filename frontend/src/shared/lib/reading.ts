import type { ProcessOrderResponse } from '../types/api'

export interface ParsedReading {
  impactPhrase: string
  development: string
  advice: string
}

function asText(value: unknown): string {
  if (typeof value === 'string') {
    return value.trim()
  }
  if (typeof value === 'number' || typeof value === 'boolean') {
    return String(value)
  }
  return ''
}

function asRecord(value: unknown): Record<string, unknown> | null {
  if (typeof value === 'object' && value !== null && !Array.isArray(value)) {
    return value as Record<string, unknown>
  }
  return null
}

export function parseReadingResult(response: ProcessOrderResponse): ParsedReading {
  let parsedText: unknown = null
  if (typeof response.result_text === 'string' && response.result_text.trim()) {
    try {
      parsedText = JSON.parse(response.result_text)
    } catch {
      parsedText = null
    }
  }

  const source = asRecord(response.result) ?? asRecord(parsedText)
  const impactPhrase = asText(source?.frase_impacto)
  const development = asText(source?.desarrollo_breve)
  const advice = asText(source?.consejo_simbolico)

  if (impactPhrase || development || advice) {
    return {
      impactPhrase: impactPhrase || 'Tu lectura está lista para ser leída.',
      development,
      advice,
    }
  }

  return {
    impactPhrase: 'Tu lectura está lista para ser leída.',
    development: response.result_text?.trim() ?? '',
    advice: '',
  }
}
