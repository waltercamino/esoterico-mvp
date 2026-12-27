export function formatPrice(price: number, currency: string): string {
  const normalizedCurrency = currency.toUpperCase()
  try {
    return new Intl.NumberFormat('es-AR', {
      style: 'currency',
      currency: normalizedCurrency,
      maximumFractionDigits: 0,
      minimumFractionDigits: 0,
    }).format(price)
  } catch {
    return `${normalizedCurrency} ${price.toLocaleString('es-AR')}`
  }
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`
  }
  if (bytes < 1024 * 1024) {
    return `${Math.round(bytes / 1024)} KB`
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function formatReadingDate(date: Date): string {
  return new Intl.DateTimeFormat('es-AR', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  }).format(date)
}
