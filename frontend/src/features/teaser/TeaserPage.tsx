import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import {
  AlertCircle,
  ArrowLeft,
  LoaderCircle,
  LockKeyhole,
  Quote,
  RotateCcw,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { apiRequest } from '../../shared/lib/api'
import { getErrorMessage } from '../../shared/lib/errors'
import { formatPrice } from '../../shared/lib/format'
import { fadeUp, pageVariants, staggerContainer } from '../../shared/lib/motion'
import { isValidUuid, rememberPendingOrder } from '../../shared/lib/session'
import { usePageTitle } from '../../shared/lib/usePageTitle'
import { LoadingRitual } from '../../shared/ui/LoadingRitual'
import type { Experience, PaymentPreferenceResponse, TeaserResponse } from '../../shared/types/api'

type TeaserStatus = 'loading' | 'ready' | 'error'

export function TeaserPage() {
  const { orderId } = useParams<{ orderId: string }>()
  const location = useLocation()
  const navigationInputType = (location.state as { inputType?: string } | null)?.inputType
  const validOrderId = isValidUuid(orderId)

  const [status, setStatus] = useState<TeaserStatus>('loading')
  const [teaser, setTeaser] = useState('')
  const [errorMessage, setErrorMessage] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [experiences, setExperiences] = useState<Experience[]>([])
  const [teaserExperienceSlug, setTeaserExperienceSlug] = useState<string | null>(null)
  const [isPaying, setIsPaying] = useState(false)
  const [payError, setPayError] = useState<string | null>(null)

  const requestRef = useRef<{ key: string; promise: Promise<TeaserResponse> } | null>(null)

  const experience =
    (teaserExperienceSlug
      ? experiences.find((item) => item.slug === teaserExperienceSlug)
      : null) ??
    experiences.find((item) => item.slug === 'lectura-de-manos') ??
    experiences[0] ??
    null
  const isTextExperience = (navigationInputType ?? experience?.input_type) === 'text'

  usePageTitle('Tu primera señal')

  useEffect(() => {
    let active = true
    apiRequest<Experience[]>('/experiences/')
      .then((list) => {
        if (!active) {
          return
        }
        setExperiences(list)
      })
      .catch(() => {
        if (active) {
          setExperiences([])
        }
      })
    return () => {
      active = false
    }
  }, [])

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
        if (data.experience?.slug) {
          setTeaserExperienceSlug(data.experience.slug)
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

  async function handleUnlock() {
    if (!validOrderId || !orderId || isPaying) {
      return
    }

    setIsPaying(true)
    setPayError(null)

    try {
      const preference = await apiRequest<PaymentPreferenceResponse>(
        `/payments/create-preference?order_id=${encodeURIComponent(orderId)}`,
        { method: 'POST' }
      )

      const checkoutUrl = new URL(preference.init_point)
      if (checkoutUrl.protocol !== 'https:' && checkoutUrl.protocol !== 'http:') {
        throw new Error('Invalid checkout URL')
      }

      rememberPendingOrder(orderId)
      window.location.assign(checkoutUrl.toString())
    } catch (error) {
      setPayError(getErrorMessage(error, 'No pudimos iniciar el pago. Inténtalo nuevamente en unos instantes.'))
      setIsPaying(false)
    }
  }

  const priceLabel = experience ? formatPrice(experience.price, experience.currency) : null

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
            className="inline-flex items-center gap-2 rounded-full border border-amber-100/15 bg-amber-100/[0.04] px-3.5 py-1.5 text-[0.68rem] font-semibold uppercase tracking-[0.26em] text-amber-100/80"
          >
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            Paso 2 de 3 · Tu primera señal
          </motion.p>

          <motion.h1
            variants={fadeUp}
            className="mx-auto mt-5 max-w-2xl text-balance font-display text-4xl font-medium leading-[0.98] tracking-[-0.02em] text-stone-50 sm:text-5xl lg:text-6xl"
          >
            Tu primera señal
            <br />
            <span className="italic text-amber-100/90">ya está aquí.</span>
          </motion.h1>

          <motion.figure
            variants={fadeUp}
            className="relative mt-10 overflow-hidden rounded-[2rem] border border-amber-100/15 bg-gradient-to-b from-white/[0.08] via-white/[0.04] to-white/[0.015] px-6 py-12 shadow-[0_35px_90px_-40px_rgba(0,0,0,1)] backdrop-blur-xl sm:px-14 sm:py-16"
          >
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -top-24 left-1/2 h-56 w-56 -translate-x-1/2 rounded-full bg-amber-200/10 blur-3xl"
            />
            <Quote
              className="mx-auto h-8 w-8 text-amber-100/40"
              strokeWidth={1}
              aria-hidden="true"
            />
            <blockquote className="relative mt-5">
              <p className="text-balance font-display text-3xl italic leading-tight text-amber-50 sm:text-4xl lg:text-5xl">
                “{teaser}”
              </p>
            </blockquote>
            <figcaption className="relative mt-7 flex items-center justify-center gap-2 text-[0.65rem] font-semibold uppercase tracking-[0.24em] text-stone-500">
              <span className="h-1 w-1 rounded-full bg-amber-200/70" aria-hidden="true" />
              {isTextExperience ? 'Interpretación simbólica de tus datos' : 'Interpretación simbólica de tu fotografía'}
              <span className="h-1 w-1 rounded-full bg-amber-200/70" aria-hidden="true" />
            </figcaption>
          </motion.figure>

          <motion.section
            variants={fadeUp}
            aria-labelledby="unlock-title"
            className="mt-8 rounded-[2rem] border border-white/10 bg-gray-950/65 p-6 text-left shadow-[0_30px_80px_-40px_rgba(0,0,0,1)] backdrop-blur-xl sm:p-8"
          >
            <div className="flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
              <div className="max-w-lg">
                <p className="text-[0.65rem] font-semibold uppercase tracking-[0.28em] text-amber-100/60">
                  Paso 3 de 3 · Lectura completa
                </p>
                <h2
                  id="unlock-title"
                  className="mt-2 font-display text-3xl font-medium leading-tight text-stone-50 sm:text-4xl"
                >
                  Lo que esta frase apenas roza.
                </h2>
                <p className="mt-3 text-sm leading-7 text-stone-400">
                  {isTextExperience
                    ? 'La lectura completa profundiza en tus números y te entrega una interpretación más amplia junto a un consejo simbólico para este momento. Es un pago único, sin suscripciones.'
                    : 'La lectura completa profundiza en tus trazos y te entrega una interpretación más amplia junto a un consejo simbólico para este momento. Es un pago único, sin suscripciones.'}
                </p>
              </div>

              <div className="w-full shrink-0 sm:w-64">
                <button
                  type="button"
                  onClick={handleUnlock}
                  disabled={isPaying}
                  aria-busy={isPaying}
                  className="inline-flex w-full items-center justify-center gap-2.5 rounded-full bg-amber-100 px-5 py-4 text-sm font-semibold leading-tight tracking-wide text-gray-950 shadow-[0_0_45px_-14px_rgba(253,230,138,0.65)] transition duration-300 hover:bg-amber-50 disabled:cursor-not-allowed disabled:opacity-70 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-100 focus-visible:ring-offset-4 focus-visible:ring-offset-gray-950"
                >
                  {isPaying ? (
                    <LoaderCircle className="h-4 w-4 shrink-0 animate-spin" aria-hidden="true" />
                  ) : (
                    <LockKeyhole className="h-4 w-4 shrink-0" aria-hidden="true" />
                  )}
                  <span>
                    {isPaying
                      ? 'Abriendo Mercado Pago...'
                      : `Revelar lectura completa${priceLabel ? ` por ${priceLabel}` : ''}`}
                  </span>
                </button>
                <p className="mt-3 flex items-center justify-center gap-2 text-center text-xs leading-5 text-stone-500">
                  <ShieldCheck className="h-4 w-4 shrink-0 text-amber-100/60" aria-hidden="true" />
                  Pago único y seguro con Mercado Pago
                </p>
              </div>
            </div>

            {payError && (
              <p
                role="alert"
                className="mt-5 flex items-start gap-2 rounded-xl border border-rose-300/20 bg-rose-400/[0.08] px-4 py-3 text-sm leading-6 text-rose-100"
              >
                <AlertCircle className="mt-1 h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{payError}</span>
              </p>
            )}
          </motion.section>

          <motion.p variants={fadeUp} className="mt-7 text-xs leading-6 text-stone-500">
            Tu primera señal ya es tuya. La lectura completa es opcional y solo se genera después de confirmar el pago.
          </motion.p>
        </motion.div>
      )}

      {status === 'error' && (
        <div role="alert" className="mx-auto flex min-h-[58vh] max-w-2xl flex-col items-center justify-center text-center">
          <span className="flex h-14 w-14 items-center justify-center rounded-full border border-amber-100/15 bg-amber-100/[0.05] text-amber-100/80">
            <AlertCircle className="h-6 w-6" strokeWidth={1.5} aria-hidden="true" />
          </span>
          <p className="mt-6 text-[0.68rem] font-semibold uppercase tracking-[0.28em] text-amber-100/65">
            La señal se interrumpió
          </p>
          <h1 className="mt-4 text-balance font-display text-4xl font-medium text-stone-50 sm:text-5xl">
            No pudimos mostrar tu primera señal.
          </h1>
          <p className="mt-4 max-w-md text-pretty text-sm leading-7 text-stone-400">{errorMessage}</p>
          <div className="mt-8 flex flex-col items-center gap-3 sm:flex-row">
            {validOrderId && (
              <button
                type="button"
                onClick={() => setAttempt((value) => value + 1)}
                className="inline-flex items-center gap-2 rounded-full bg-amber-100 px-5 py-3 text-sm font-semibold text-gray-950 transition-colors hover:bg-amber-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-100 focus-visible:ring-offset-4 focus-visible:ring-offset-gray-950"
              >
                <RotateCcw className="h-4 w-4" aria-hidden="true" />
                Intentar nuevamente
              </button>
            )}
            <Link
              to="/"
              className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.04] px-5 py-3 text-sm font-medium text-stone-200 transition-colors hover:border-amber-100/30 hover:text-amber-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-200/70 focus-visible:ring-offset-4 focus-visible:ring-offset-gray-950"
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
