import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import {
  AlertCircle,
  ArrowLeft,
  LockKeyhole,
  Quote,
  RotateCcw,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { apiRequest } from '../../shared/lib/api'
import { getErrorMessage } from '../../shared/lib/errors'
import { formatPrice } from '../../shared/lib/format'
import { fadeUp, pageVariants, staggerContainer } from '../../shared/lib/motion'
import { isValidUuid } from '../../shared/lib/session'
import { usePageTitle } from '../../shared/lib/usePageTitle'
import { useAuth } from '../../shared/ui/AuthController'
import { GuardianPresence } from '../../shared/ui/GuardianPresence'
import { LoadingRitual } from '../../shared/ui/LoadingRitual'
import type { TeaserResponse } from '../../shared/types/api'
import { PaymentForm } from '../payment/PaymentForm'

type TeaserStatus = 'loading' | 'ready' | 'error'

export function TeaserPage() {
  const { orderId } = useParams<{ orderId: string }>()
  const location = useLocation()
  const navigate = useNavigate()
  const { user, isLoading: isAuthLoading, openAuthModal } = useAuth()
  const navigationInputType = (location.state as { inputType?: string } | null)?.inputType
  const validOrderId = isValidUuid(orderId)

  const [status, setStatus] = useState<TeaserStatus>('loading')
  const [teaser, setTeaser] = useState('')
  const [errorMessage, setErrorMessage] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [offer, setOffer] = useState<{ price: number; currency: string } | null>(null)
  const [experienceInputType, setExperienceInputType] = useState<string | undefined>(navigationInputType)

  const requestRef = useRef<{ key: string; promise: Promise<TeaserResponse> } | null>(null)

  const isTextExperience = (navigationInputType ?? experienceInputType) === 'text'

  usePageTitle('Tu primera señal')

  useEffect(() => {
    if (!validOrderId || !orderId) {
      setErrorMessage('El enlace de tu lectura no es válido o está incompleto. Vuelve a comenzar para recibir tu primera señal.')
      setStatus('error')
      return
    }

    const key = `${orderId}:${attempt}`
    if (!requestRef.current || requestRef.current.key !== key) {
      requestRef.current = {
        key,
        promise: apiRequest<TeaserResponse>(`/orders/${encodeURIComponent(orderId)}/generate-teaser`, {
          method: 'POST',
        }),
      }
    }

    let active = true
    setStatus('loading')
    setErrorMessage('')

    requestRef.current.promise
      .then((data) => {
        if (!active) {
          return
        }
        setTeaser(data.teaser)
        if (typeof data.price === 'number' && data.currency) {
          setOffer({ price: data.price, currency: data.currency })
        }
        if (data.experience?.input_type) {
          setExperienceInputType(data.experience.input_type)
        }
        setStatus('ready')
      })
      .catch((error: unknown) => {
        if (!active) {
          return
        }
        setErrorMessage(getErrorMessage(error, 'No pudimos revelar tu primera señal. Inténtalo nuevamente.'))
        setStatus('error')
      })

    return () => {
      active = false
    }
  }, [attempt, orderId, validOrderId])

  return (
    <motion.main
      variants={pageVariants}
      initial="initial"
      animate="animate"
      exit="exit"
      className="mx-auto w-full max-w-4xl px-5 pb-20 pt-2 sm:px-8 sm:pt-4"
    >
      {status === 'ready' && (
        <motion.div
          variants={staggerContainer}
          initial="hidden"
          animate="visible"
          className="text-center"
        >
          <motion.p
            variants={fadeUp}
            className="inline-flex items-center gap-2 rounded-full border border-orathum-gold/15 bg-orathum-gold/[0.04] px-3.5 py-1.5 text-[0.68rem] font-semibold uppercase tracking-[0.26em] text-orathum-gold/80"
          >
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            Paso 2 de 3 · Tu primera señal
          </motion.p>

          <motion.h1
            variants={fadeUp}
            className="mx-auto mt-5 max-w-2xl text-balance font-display text-4xl font-medium leading-[0.98] tracking-[-0.02em] text-orathum-ivory sm:text-5xl lg:text-6xl"
          >
            Tu primera señal
            <br />
            <span className="italic text-orathum-gold/90">ya está aquí.</span>
          </motion.h1>

          <motion.figure
            variants={fadeUp}
            className="relative mt-10 overflow-hidden rounded-[2rem] border border-orathum-gold/15 bg-gradient-to-b from-white/[0.08] via-white/[0.04] to-white/[0.015] px-6 py-12 shadow-[0_35px_90px_-40px_rgba(0,0,0,1)] backdrop-blur-xl sm:px-14 sm:py-16"
          >
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -top-24 left-1/2 h-56 w-56 -translate-x-1/2 rounded-full bg-orathum-gold/10 blur-3xl"
            />
            <Quote
              className="mx-auto h-8 w-8 text-orathum-gold/40"
              strokeWidth={1}
              aria-hidden="true"
            />
            <blockquote className="relative mt-5">
              <p className="text-balance font-display text-3xl italic leading-tight text-orathum-ivory sm:text-4xl lg:text-5xl">
                “{teaser}”
              </p>
            </blockquote>
            <figcaption className="relative mt-7 flex items-center justify-center gap-2 text-[0.65rem] font-semibold uppercase tracking-[0.24em] text-orathum-ivory/55">
              <span className="h-1 w-1 rounded-full bg-orathum-gold/70" aria-hidden="true" />
              {isTextExperience ? 'Interpretación simbólica de tus datos' : 'Interpretación simbólica de tu fotografía'}
              <span className="h-1 w-1 rounded-full bg-orathum-gold/70" aria-hidden="true" />
            </figcaption>
          </motion.figure>

          <motion.section
            variants={fadeUp}
            aria-labelledby="unlock-title"
            className="mx-auto mt-8 max-w-2xl text-left"
          >
            <div className="text-center">
              <p className="text-[0.65rem] font-semibold uppercase tracking-[0.28em] text-orathum-gold/60">
                Paso 3 de 3 · Lectura completa
              </p>
              <h2
                id="unlock-title"
                className="mt-2 font-display text-3xl font-medium leading-tight text-orathum-ivory sm:text-4xl"
              >
                Lo que esta frase apenas roza.
              </h2>
              <p className="mx-auto mt-3 max-w-xl text-sm leading-7 text-orathum-ivory/65">
                {isTextExperience
                  ? 'La lectura completa profundiza en tus números y te entrega una interpretación más amplia junto a un consejo simbólico para este momento. Es un pago único, sin suscripciones.'
                  : 'La lectura completa profundiza en tus trazos y te entrega una interpretación más amplia junto a un consejo simbólico para este momento. Es un pago único, sin suscripciones.'}
              </p>
            </div>

            {offer && (
              <motion.div
                variants={fadeUp}
                className="mt-8 flex flex-col items-center gap-5 rounded-[2rem] border border-orathum-gold/20 bg-orathum-night/70 p-5 text-center backdrop-blur-xl sm:flex-row sm:p-6 sm:text-left"
              >
                <div className="relative shrink-0 overflow-hidden rounded-2xl border border-orathum-gold/15 bg-orathum-deep">
                  <GuardianPresence
                    variant="subtle"
                    className="block aspect-[4/5] w-24 object-cover object-top sm:w-28"
                  />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-[0.62rem] font-semibold uppercase tracking-[0.28em] text-orathum-gold/75">
                    Tu lectura completa
                  </p>
                  <p className="mt-1 font-display text-3xl font-medium leading-none text-orathum-ivory sm:text-4xl">
                    {formatPrice(offer.price, offer.currency)}
                  </p>
                  <p className="mt-2 text-sm leading-6 text-orathum-ivory/65">
                    Pago único, sin suscripciones. Incluye tu lectura extendida y un consejo simbólico.
                  </p>
                </div>
              </motion.div>
            )}

            <div className="mt-5">
              {isAuthLoading ? (
                <p className="rounded-2xl border border-white/10 bg-white/[0.03] px-5 py-6 text-center text-sm text-orathum-ivory/65">
                  Verificando tu sesión...
                </p>
              ) : !user ? (
                <div className="rounded-[2rem] border border-white/10 bg-orathum-deep/60 p-6 text-center backdrop-blur-xl sm:p-8">
                  <p className="mx-auto max-w-md text-sm leading-7 text-orathum-ivory/65">
                    Ingresa con tu cuenta para pagar y revelar tu lectura completa. Así conservas tu historial y
                    puedes recuperar tus lecturas desde cualquier dispositivo.
                  </p>
                  <button
                    type="button"
                    onClick={openAuthModal}
                    className="mt-5 inline-flex w-full items-center justify-center gap-2.5 rounded-full bg-orathum-gold px-5 py-4 text-sm font-semibold leading-tight tracking-wide text-orathum-deep shadow-[0_0_45px_-14px_rgba(185,154,98,0.55)] transition duration-300 hover:bg-orathum-ivory focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-gold focus-visible:ring-offset-4 focus-visible:ring-offset-orathum-deep sm:w-auto"
                  >
                    <LockKeyhole className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>Ingresar para revelar lectura completa</span>
                  </button>
                  <p className="mt-3 text-xs leading-5 text-orathum-ivory/55">
                    Tu primera señal seguirá guardada mientras te identificas.
                  </p>
                </div>
              ) : offer && orderId ? (
                <PaymentForm
                  orderId={orderId}
                  amount={offer.price}
                  currency={offer.currency}
                  onSuccess={() => navigate(`/resultado/${orderId}`)}
                />
              ) : (
                <p className="rounded-2xl border border-white/10 bg-white/[0.03] px-5 py-6 text-center text-sm text-orathum-ivory/65">
                  Preparando el formulario de pago...
                </p>
              )}
            </div>

            <p className="mt-5 flex items-center justify-center gap-2 text-center text-xs leading-5 text-orathum-ivory/55">
              <ShieldCheck className="h-4 w-4 shrink-0 text-orathum-gold/60" aria-hidden="true" />
              Pago único y seguro con Mercado Pago
            </p>
          </motion.section>

          <motion.p variants={fadeUp} className="mt-7 text-xs leading-6 text-orathum-ivory/55">
            Tu primera señal ya es tuya. La lectura completa es opcional y solo se genera después de confirmar el pago.
          </motion.p>
        </motion.div>
      )}

      {status === 'error' && (
        <div role="alert" className="mx-auto flex min-h-[58vh] max-w-2xl flex-col items-center justify-center text-center">
          <span className="flex h-14 w-14 items-center justify-center rounded-full border border-orathum-gold/15 bg-orathum-gold/[0.05] text-orathum-gold/80">
            <AlertCircle className="h-6 w-6" strokeWidth={1.5} aria-hidden="true" />
          </span>
          <p className="mt-6 text-[0.68rem] font-semibold uppercase tracking-[0.28em] text-orathum-gold/65">
            La señal se interrumpió
          </p>
          <h1 className="mt-4 text-balance font-display text-4xl font-medium text-orathum-ivory sm:text-5xl">
            No pudimos mostrar tu primera señal.
          </h1>
          <p className="mt-4 max-w-md text-pretty text-sm leading-7 text-orathum-ivory/65">{errorMessage}</p>
          <div className="mt-8 flex flex-col items-center gap-3 sm:flex-row">
            {validOrderId && (
              <button
                type="button"
                onClick={() => setAttempt((value) => value + 1)}
                className="inline-flex items-center gap-2 rounded-full bg-orathum-gold px-5 py-3 text-sm font-semibold text-orathum-deep transition-colors hover:bg-orathum-ivory focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-gold focus-visible:ring-offset-4 focus-visible:ring-offset-orathum-deep"
              >
                <RotateCcw className="h-4 w-4" aria-hidden="true" />
                Intentar nuevamente
              </button>
            )}
            <Link
              to="/"
              className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.04] px-5 py-3 text-sm font-medium text-orathum-ivory/85 transition-colors hover:border-orathum-gold/30 hover:text-orathum-ivory focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-gold/70 focus-visible:ring-offset-4 focus-visible:ring-offset-orathum-deep"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              Volver al inicio
            </Link>
          </div>
        </div>
      )}

      <AnimatePresence>
        {status === 'loading' && (
          <LoadingRitual
            title={isTextExperience ? 'Leyendo tus números' : 'Leyendo las líneas de tu mano'}
            subtitle={
              isTextExperience
                ? 'Estamos preparando tu primera señal a partir de tus datos. Puede tomar unos segundos.'
                : 'Estamos preparando tu primera señal. Puede tomar unos segundos.'
            }
          />
        )}
      </AnimatePresence>
    </motion.main>
  )
}
