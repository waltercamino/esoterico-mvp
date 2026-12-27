import { ApiError } from './api'

const KNOWN_MESSAGES: Array<[RegExp, string]> = [
  [/MERCADOPAGO_ACCESS_TOKEN is not configured/i, 'El pago no está disponible en este momento. Vuelve a intentarlo en unos minutos.'],
  [/Error creating preference|Invalid preference response|MERCADOPAGO/i, 'No pudimos iniciar el pago con Mercado Pago. Inténtalo nuevamente en unos instantes.'],
  [/Order must be paid before processing/i, 'Tu lectura aún no está desbloqueada. Completa el pago para revelarla.'],
  [/Order not found/i, 'No encontramos este pedido. Puede que pertenezca a otra sesión.'],
  [/Order must have an image uploaded/i, 'Primero necesitas subir una fotografía de tu mano.'],
  [/Unsupported file type/i, 'Formato no compatible. Sube una imagen JPG, PNG o WEBP.'],
  [/File too large/i, 'La imagen supera el límite de 5 MB.'],
  [/not a valid JPEG|Empty file/i, 'El archivo no parece una imagen válida.'],
  [/Cannot upload image for an order in status/i, 'Este pedido ya no admite cambios en su fotografía.'],
  [/Order is already paid/i, 'Este pedido ya fue pagado.'],
  [/is not valid for payment/i, 'Este pedido ya no está disponible para pago.'],
  [/Experience not found/i, 'No encontramos esta experiencia. Puede que ya no esté disponible.'],
  [/Invalid image path|Uploaded image file not found|no image_path/i, 'No pudimos encontrar tu fotografía. Vuelve a subirla para continuar.'],
]

export function getErrorMessage(
  error: unknown,
  fallback = 'Algo no salió como esperábamos. Inténtalo nuevamente.'
): string {
  if (!(error instanceof ApiError)) {
    return fallback
  }

  if (error.status === 0) {
    return error.detail
  }

  const known = KNOWN_MESSAGES.find(([pattern]) => pattern.test(error.detail))
  if (known) {
    return known[1]
  }

  if (error.status >= 500) {
    return 'El servicio está tomando un momento de pausa. Inténtalo nuevamente en unos instantes.'
  }

  return fallback
}
