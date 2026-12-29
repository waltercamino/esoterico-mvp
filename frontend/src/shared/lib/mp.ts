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

interface MercadoPagoInstance {
  createCardToken: (data: CardTokenPayload) => Promise<{ id: string }>
}

interface MercadoPagoConstructor {
  new (publicKey: string): MercadoPagoInstance
}

declare global {
  interface Window {
    MercadoPago?: MercadoPagoConstructor
  }
}

export async function createCardToken(
  publicKey: string,
  cardData: CardTokenRequest
): Promise<string> {
  if (!window.MercadoPago) {
    throw new Error('MercadoPago SDK not loaded')
  }

  const expirationYear =
    cardData.expirationYear.length === 2 ? `20${cardData.expirationYear}` : cardData.expirationYear
  const mp = new window.MercadoPago(publicKey)
  const token = await mp.createCardToken({
    cardNumber: cardData.cardNumber.replace(/\s/g, ''),
    cardExpirationMonth: cardData.expirationMonth,
    cardExpirationYear: expirationYear,
    securityCode: cardData.securityCode,
    cardholderName: cardData.cardholderName,
    identificationType: cardData.identificationType,
    identificationNumber: cardData.identificationNumber,
  })

  return token.id
}
