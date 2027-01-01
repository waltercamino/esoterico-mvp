import type { PalmLineDescriptions, ProcessOrderResponse } from '../types/api'

export interface ParsedReading {
  impactPhrase: string
  development: string
  advice: string
  lineDescriptions: PalmLineDescriptions
}

const PALM_LINE_KEYS = ['heart', 'head', 'life'] as const

function asLineDescriptions(value: unknown): PalmLineDescriptions {
  const record = asRecord(value)
  if (!record) {
    return {}
  }
  const descriptions: PalmLineDescriptions = {}
  for (const key of PALM_LINE_KEYS) {
    const text = asText(record[key])
    if (text) {
      descriptions[key] = text
    }
  }
  return descriptions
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

  const resultSource = asRecord(response.result)
  const textSource = asRecord(parsedText)
  const source = resultSource ?? textSource
  const impactPhrase = asText(source?.frase_impacto)
  const development = asText(source?.desarrollo_breve)
  const advice = asText(source?.consejo_simbolico)
  const lineDescriptions = {
    ...asLineDescriptions(textSource?.line_descriptions ?? textSource?.lineas),
    ...asLineDescriptions(resultSource?.line_descriptions ?? resultSource?.lineas),
  }

  if (impactPhrase || development || advice) {
    return {
      impactPhrase: impactPhrase || 'Tu lectura está lista para ser leída.',
      development,
      advice,
      lineDescriptions,
    }
  }

  return {
    impactPhrase: 'Tu lectura está lista para ser leída.',
    development: response.result_text?.trim() ?? '',
    advice: '',
    lineDescriptions,
  }
}
