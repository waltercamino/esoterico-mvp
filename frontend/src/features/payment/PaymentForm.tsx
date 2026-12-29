import { useState, type FormEvent } from 'react'
import { motion } from 'framer-motion'
import { CreditCard, LockKeyhole, LoaderCircle } from 'lucide-react'
import { apiRequest } from '../../shared/lib/api'
import { createCardToken } from '../../shared/lib/mp'
import { getErrorMessage } from '../../shared/lib/errors'
import { fadeUp } from '../../shared/lib/motion'
import type { PaymentPreferenceResponse } from '../../shared/types/api'

const PUBLIC_KEY = import.meta.env.VITE_MP_PUBLIC_KEY || 'APP_USR-3e7fcdd1-88da-43f1-8933-a6571e0318ee'

interface PaymentFormProps {
  orderId: string
  amount: number
  currency: string
  onSuccess: () => void
}

export function PaymentForm({ orderId, amount, currency, onSuccess }: PaymentFormProps) {
  const [isProcessing, setIsProcessing] = useState(false)
  const [error, setError] = useState('')
  const [formData, setFormData] = useState({
    cardNumber: '5031 7557 3453 0604',
    expirationMonth: '11',
    expirationYear: '30',
    securityCode: '123',
    cardholderName: 'APRO',
    identificationType: 'DNI',
    identificationNumber: '12345678',
  })

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setIsProcessing(true)
    setError('')

    try {
      const cardToken = await createCardToken(PUBLIC_KEY, formData)

      const payment = await apiRequest<PaymentPreferenceResponse>(
        `/payments/create-preference?order_id=${orderId}`,
        {
          method: 'POST',
          body: JSON.stringify({
            card_token: cardToken,
            payer_email: 'test_buyer@esoterico.dev',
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
      className="rounded-[2rem] border border-white/10 bg-gray-950/60 p-6 backdrop-blur-xl sm:p-8"
    >
      <div className="mb-6 flex items-center gap-3">
        <CreditCard className="h-6 w-6 text-amber-100/80" aria-hidden="true" />
        <h2 className="font-display text-2xl font-medium text-stone-50">Datos de pago</h2>
      </div>

      <div className="space-y-4">
        <div>
          <label
            htmlFor="mp-card-number"
            className="text-xs font-semibold uppercase tracking-wider text-stone-400"
          >
            Número de tarjeta
          </label>
          <input
            id="mp-card-number"
            type="text"
            inputMode="numeric"
            autoComplete="cc-number"
            value={formData.cardNumber}
            onChange={(e) => setFormData({ ...formData, cardNumber: e.target.value })}
            className="mt-1 w-full rounded-xl border border-white/10 bg-white/5 px-4 py-3 text-stone-100 focus:border-amber-100/40 focus:outline-none"
            placeholder="5031 7557 3453 0604"
          />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label
              htmlFor="mp-exp-month"
              className="text-xs font-semibold uppercase tracking-wider text-stone-400"
            >
              Vencimiento
            </label>
            <div className="mt-1 flex gap-2">
              <input
                id="mp-exp-month"
                type="text"
                inputMode="numeric"
                autoComplete="cc-exp-month"
                value={formData.expirationMonth}
                onChange={(e) => setFormData({ ...formData, expirationMonth: e.target.value })}
                className="w-full rounded-xl border border-white/10 bg-white/5 px-4 py-3 text-stone-100 focus:border-amber-100/40 focus:outline-none"
                placeholder="MM"
              />
              <input
                aria-label="Año de vencimiento"
                type="text"
                inputMode="numeric"
                autoComplete="cc-exp-year"
                value={formData.expirationYear}
                onChange={(e) => setFormData({ ...formData, expirationYear: e.target.value })}
                className="w-full rounded-xl border border-white/10 bg-white/5 px-4 py-3 text-stone-100 focus:border-amber-100/40 focus:outline-none"
                placeholder="YY"
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="mp-cvv"
              className="text-xs font-semibold uppercase tracking-wider text-stone-400"
            >
              CVV
            </label>
            <input
              id="mp-cvv"
              type="text"
              inputMode="numeric"
              autoComplete="cc-csc"
              value={formData.securityCode}
              onChange={(e) => setFormData({ ...formData, securityCode: e.target.value })}
              className="mt-1 w-full rounded-xl border border-white/10 bg-white/5 px-4 py-3 text-stone-100 focus:border-amber-100/40 focus:outline-none"
              placeholder="123"
            />
          </div>
        </div>

        <div>
          <label
            htmlFor="mp-cardholder"
            className="text-xs font-semibold uppercase tracking-wider text-stone-400"
          >
            Nombre del titular
          </label>
          <input
            id="mp-cardholder"
            type="text"
            autoComplete="cc-name"
            value={formData.cardholderName}
            onChange={(e) => setFormData({ ...formData, cardholderName: e.target.value })}
            className="mt-1 w-full rounded-xl border border-white/10 bg-white/5 px-4 py-3 text-stone-100 focus:border-amber-100/40 focus:outline-none"
            placeholder="APRO"
          />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label
              htmlFor="mp-id-type"
              className="text-xs font-semibold uppercase tracking-wider text-stone-400"
            >
              Tipo de documento
            </label>
            <input
              id="mp-id-type"
              type="text"
              value={formData.identificationType}
              onChange={(e) => setFormData({ ...formData, identificationType: e.target.value })}
              className="mt-1 w-full rounded-xl border border-white/10 bg-white/5 px-4 py-3 text-stone-100 focus:border-amber-100/40 focus:outline-none"
              placeholder="DNI"
            />
          </div>

          <div>
            <label
              htmlFor="mp-id-number"
              className="text-xs font-semibold uppercase tracking-wider text-stone-400"
            >
              Número de documento
            </label>
            <input
              id="mp-id-number"
              type="text"
              inputMode="numeric"
              value={formData.identificationNumber}
              onChange={(e) => setFormData({ ...formData, identificationNumber: e.target.value })}
              className="mt-1 w-full rounded-xl border border-white/10 bg-white/5 px-4 py-3 text-stone-100 focus:border-amber-100/40 focus:outline-none"
              placeholder="12345678"
            />
          </div>
        </div>
      </div>

      <div className="mt-6 flex items-center justify-between border-t border-white/10 pt-6">
        <div>
          <p className="text-xs text-stone-400">Total a pagar</p>
          <p className="font-display text-2xl text-amber-100">
            {new Intl.NumberFormat('es-AR', {
              style: 'currency',
              currency: currency.toUpperCase(),
            }).format(amount)}
          </p>
        </div>

        <button
          type="submit"
          disabled={isProcessing}
          className="inline-flex items-center gap-2 rounded-full bg-amber-100 px-6 py-3 text-sm font-semibold text-gray-950 shadow-glow-gold transition hover:bg-amber-50 disabled:opacity-70"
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
        <p className="mt-4 rounded-xl border border-rose-300/20 bg-rose-400/10 px-4 py-3 text-sm text-rose-100">
          {error}
        </p>
      )}
    </motion.form>
  )
}
