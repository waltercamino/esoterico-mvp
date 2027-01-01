import { useState, type FormEvent } from 'react'
import { motion } from 'framer-motion'
import { CreditCard, LockKeyhole, LoaderCircle } from 'lucide-react'
import { apiRequest } from '../../shared/lib/api'
import { createCardToken } from '../../shared/lib/mp'
import { getErrorMessage } from '../../shared/lib/errors'
import { fadeUp } from '../../shared/lib/motion'
import { useAuth } from '../../shared/ui/AuthController'
import type { PaymentPreferenceResponse } from '../../shared/types/api'

const MP_PUBLIC_KEY = (import.meta.env.VITE_MP_PUBLIC_KEY || '').trim()

interface PaymentFormProps {
  orderId: string
  amount: number
  currency: string
  onSuccess: () => void
}

export function PaymentForm({ orderId, amount, currency, onSuccess }: PaymentFormProps) {
  const { user } = useAuth()
  const [isProcessing, setIsProcessing] = useState(false)
  const [error, setError] = useState('')
  const [installments, setInstallments] = useState(1)
  const [formData, setFormData] = useState({
    cardNumber: '',
    expirationMonth: '',
    expirationYear: '',
    securityCode: '',
    cardholderName: '',
    identificationType: '',
    identificationNumber: '',
  })

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setIsProcessing(true)
    setError('')

    try {
      if (!MP_PUBLIC_KEY) {
        setError('El pago no está disponible: falta configurar VITE_MP_PUBLIC_KEY.')
        return
      }

      const payerEmail = user?.email?.trim()
      if (!payerEmail) {
        setError('Tu cuenta no tiene un correo asociado para procesar el pago. Vuelve a iniciar sesión.')
        return
      }

      const { cardToken, paymentMethodId } = await createCardToken(MP_PUBLIC_KEY, formData)

      const payment = await apiRequest<PaymentPreferenceResponse>(
        `/payments/create-preference?order_id=${orderId}`,
        {
          method: 'POST',
          body: JSON.stringify({
            card_token: cardToken,
            payer_email: payerEmail,
            payment_method_id: paymentMethodId,
            installments,
          }),
        }
      )

      if (payment.status === 'rejected') {
        setError('El pago fue rechazado. Verifica los datos de la tarjeta e inténtalo nuevamente.')
        return
      }

      onSuccess()
    } catch (err) {
      setError(getErrorMessage(err, 'No pudimos procesar el pago. Inténtalo nuevamente.'))
    } finally {
      setIsProcessing(false)
    }
  }

  return (
    <motion.form
      variants={fadeUp}
      onSubmit={handleSubmit}
      className="rounded-xl border border-orathum-copper/20 bg-orathum-plum/95 p-6 backdrop-blur-xl sm:p-8"
    >
      <div className="mb-6 flex items-center gap-3">
        <CreditCard className="h-6 w-6 text-orathum-ivory" aria-hidden="true" />
        <h2 className="font-display text-2xl font-medium text-orathum-ivory">Datos de pago</h2>
      </div>

      <div className="space-y-4">
        <div>
          <label
            htmlFor="mp-card-number"
            className="text-xs font-semibold uppercase tracking-wider text-orathum-ivory/70"
          >
            Número de tarjeta
          </label>
          <input
            id="mp-card-number"
            type="text"
            inputMode="numeric"
            autoComplete="cc-number"
            required
            value={formData.cardNumber}
            onChange={(e) => setFormData({ ...formData, cardNumber: e.target.value })}
            className="mt-1 w-full rounded-xl border border-orathum-copper/20 bg-orathum-ivory/10 px-4 py-3 text-orathum-ivory placeholder:text-orathum-ivory/40 focus:border-orathum-copper-light focus:ring-2 focus:ring-orathum-copper-light/30"
            placeholder="0000 0000 0000 0000"
          />
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label
              htmlFor="mp-exp-month"
              className="text-xs font-semibold uppercase tracking-wider text-orathum-ivory/70"
            >
              Vencimiento
            </label>
            <div className="mt-1 flex gap-2">
              <input
                id="mp-exp-month"
                type="text"
                inputMode="numeric"
                autoComplete="cc-exp-month"
                required
                maxLength={2}
                value={formData.expirationMonth}
                onChange={(e) => setFormData({ ...formData, expirationMonth: e.target.value })}
                className="w-full rounded-xl border border-orathum-copper/20 bg-orathum-ivory/10 px-4 py-3 text-orathum-ivory placeholder:text-orathum-ivory/40 focus:border-orathum-copper-light focus:ring-2 focus:ring-orathum-copper-light/30"
                placeholder="MM"
              />
              <input
                aria-label="Año de vencimiento"
                type="text"
                inputMode="numeric"
                autoComplete="cc-exp-year"
                required
                maxLength={4}
                value={formData.expirationYear}
                onChange={(e) => setFormData({ ...formData, expirationYear: e.target.value })}
                className="w-full rounded-xl border border-orathum-copper/20 bg-orathum-ivory/10 px-4 py-3 text-orathum-ivory placeholder:text-orathum-ivory/40 focus:border-orathum-copper-light focus:ring-2 focus:ring-orathum-copper-light/30"
                placeholder="AA"
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="mp-cvv"
              className="text-xs font-semibold uppercase tracking-wider text-orathum-ivory/70"
            >
              CVV
            </label>
            <input
              id="mp-cvv"
              type="text"
              inputMode="numeric"
              autoComplete="cc-csc"
              required
              maxLength={4}
              value={formData.securityCode}
              onChange={(e) => setFormData({ ...formData, securityCode: e.target.value })}
              className="mt-1 w-full rounded-xl border border-orathum-copper/20 bg-orathum-ivory/10 px-4 py-3 text-orathum-ivory placeholder:text-orathum-ivory/40 focus:border-orathum-copper-light focus:ring-2 focus:ring-orathum-copper-light/30"
              placeholder="CVV"
            />
          </div>
        </div>

        <div>
          <label
            htmlFor="mp-cardholder"
            className="text-xs font-semibold uppercase tracking-wider text-orathum-ivory/70"
          >
            Nombre del titular
          </label>
          <input
            id="mp-cardholder"
            type="text"
            autoComplete="cc-name"
            required
            value={formData.cardholderName}
            onChange={(e) => setFormData({ ...formData, cardholderName: e.target.value })}
            className="mt-1 w-full rounded-xl border border-orathum-copper/20 bg-orathum-ivory/10 px-4 py-3 text-orathum-ivory placeholder:text-orathum-ivory/40 focus:border-orathum-copper-light focus:ring-2 focus:ring-orathum-copper-light/30"
            placeholder="Como figura en la tarjeta"
          />
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label
              htmlFor="mp-installments"
              className="text-xs font-semibold uppercase tracking-wider text-orathum-ivory/70"
            >
              Cuotas
            </label>
            <select
              id="mp-installments"
              value={installments}
              onChange={(e) => setInstallments(Number(e.target.value))}
              className="mt-1 w-full rounded-xl border border-orathum-copper/20 bg-orathum-ivory/10 px-4 py-3 text-orathum-ivory focus:border-orathum-copper-light focus:ring-2 focus:ring-orathum-copper-light/30"
            >
              {[1, 2, 3, 6, 12].map((option) => (
                <option key={option} value={option} className="bg-orathum-plum">
                  {option === 1 ? '1 pago' : `${option} cuotas`}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="mp-id-type"
              className="text-xs font-semibold uppercase tracking-wider text-orathum-ivory/70"
            >
              Tipo de documento
            </label>
            <input
              id="mp-id-type"
              type="text"
              required
              value={formData.identificationType}
              onChange={(e) => setFormData({ ...formData, identificationType: e.target.value })}
              className="mt-1 w-full rounded-xl border border-orathum-copper/20 bg-orathum-ivory/10 px-4 py-3 text-orathum-ivory placeholder:text-orathum-ivory/40 focus:border-orathum-copper-light focus:ring-2 focus:ring-orathum-copper-light/30"
              placeholder="DNI"
            />
          </div>

          <div>
            <label
              htmlFor="mp-id-number"
              className="text-xs font-semibold uppercase tracking-wider text-orathum-ivory/70"
            >
              Número de documento
            </label>
            <input
              id="mp-id-number"
              type="text"
              inputMode="numeric"
              required
              value={formData.identificationNumber}
              onChange={(e) => setFormData({ ...formData, identificationNumber: e.target.value })}
              className="mt-1 w-full rounded-xl border border-orathum-copper/20 bg-orathum-ivory/10 px-4 py-3 text-orathum-ivory placeholder:text-orathum-ivory/40 focus:border-orathum-copper-light focus:ring-2 focus:ring-orathum-copper-light/30"
              placeholder="Sin puntos"
            />
          </div>
        </div>
      </div>

      <div className="mt-6 flex flex-col gap-4 border-t border-orathum-copper/20 pt-6 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-orathum-ivory/60">Total a pagar</p>
          <p className="mt-1 font-display text-3xl text-orathum-copper-light">
            {new Intl.NumberFormat('es-AR', {
              style: 'currency',
              currency: currency.toUpperCase(),
              maximumFractionDigits: 0,
            }).format(amount)}
          </p>
        </div>

        <button
          type="submit"
          disabled={isProcessing}
          className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-sm bg-orathum-copper-light px-6 py-3 text-sm font-semibold text-orathum-plum shadow-paper transition-colors hover:bg-orathum-ivory disabled:cursor-not-allowed disabled:opacity-70 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-light focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-plum sm:w-auto"
        >
          {isProcessing ? (
            <>
              <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
              Procesando...
            </>
          ) : (
            <>
              <LockKeyhole className="h-4 w-4" aria-hidden="true" />
              Pagar y revelar
            </>
          )}
        </button>
      </div>

      {error && (
        <p role="alert" className="mt-4 rounded-xl border border-orathum-burgundy/60 bg-orathum-burgundy/25 px-4 py-3 text-sm text-orathum-ivory">
          {error}
        </p>
      )}
    </motion.form>
  )
}
