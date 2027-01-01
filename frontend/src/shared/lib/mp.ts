export interface CardTokenRequest {
  cardNumber: string
  expirationMonth: string
  expirationYear: string
  securityCode: string
  cardholderName: string
  identificationType: string
  identificationNumber: string
}

interface CardTokenPayload {
  cardNumber: string
  cardExpirationMonth: string
  cardExpirationYear: string
  securityCode: string
  cardholderName: string
  identificationType: string
  identificationNumber: string
}

interface CardTokenResponse {
  id: string
  payment_method_id?: string
}

interface PaymentMethodsResponse {
  results?: Array<{ id?: string }>
}

interface MercadoPagoInstance {
  createCardToken: (data: CardTokenPayload) => Promise<CardTokenResponse>
  getPaymentMethods?: (options: { bin: string }) => Promise<PaymentMethodsResponse>
}

interface MercadoPagoConstructor {
  new (publicKey: string): MercadoPagoInstance
}

export interface CardPaymentToken {
  cardToken: string
  paymentMethodId: string
}

declare global {
  interface Window {
    MercadoPago?: MercadoPagoConstructor
  }
}

export async function createCardToken(
  publicKey: string,
  cardData: CardTokenRequest
): Promise<CardPaymentToken> {
  const normalizedPublicKey = publicKey.trim()
  if (!normalizedPublicKey) {
    throw new Error('Mercado Pago public key is not configured')
  }
  if (!window.MercadoPago) {
    throw new Error('MercadoPago SDK not loaded')
  }

  const cleanCardNumber = cardData.cardNumber.replace(/\s/g, '')
  const expirationYear =
    cardData.expirationYear.length === 2 ? `20${cardData.expirationYear}` : cardData.expirationYear
  const mp = new window.MercadoPago(normalizedPublicKey)
  const token = await mp.createCardToken({
    cardNumber: cleanCardNumber,
    cardExpirationMonth: cardData.expirationMonth,
    cardExpirationYear: expirationYear,
    securityCode: cardData.securityCode,
    cardholderName: cardData.cardholderName,
    identificationType: cardData.identificationType,
    identificationNumber: cardData.identificationNumber,
  })

  let paymentMethodId = token.payment_method_id?.trim() ?? ''
  if (!paymentMethodId) {
    if (typeof mp.getPaymentMethods !== 'function') {
      throw new Error('No pudimos identificar la marca de la tarjeta')
    }
    const methods = await mp.getPaymentMethods({ bin: cleanCardNumber.slice(0, 6) })
    paymentMethodId = methods.results?.[0]?.id?.trim() ?? ''
  }
  if (!paymentMethodId) {
    throw new Error('No pudimos identificar la marca de la tarjeta')
  }

  return {
    cardToken: token.id,
    paymentMethodId,
  }
}
