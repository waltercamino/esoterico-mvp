import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import {
  AlertCircle,
  ArrowLeft,
  LockKeyhole,
  Quote,
  RotateCcw,
  ShieldCheck,
} from 'lucide-react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { ApiError, apiRequest } from '../../shared/lib/api'
import { getErrorMessage } from '../../shared/lib/errors'
import { formatPrice } from '../../shared/lib/format'
import { fadeUp, pageVariants, staggerContainer } from '../../shared/lib/motion'
import { isValidUuid } from '../../shared/lib/session'
import { usePageTitle } from '../../shared/lib/usePageTitle'
import { useAuth } from '../../shared/ui/AuthController'
import { GuardianFrame } from '../../shared/ui/GuardianFrame'
import { LoadingRitual } from '../../shared/ui/LoadingRitual'
import type { TeaserResponse } from '../../shared/types/api'
import { PaymentForm } from '../payment/PaymentForm'

type TeaserStatus = 'loading' | 'ready' | 'error' | 'rejected'

interface PhotoRejection {
  message: string
  reasons: string[]
}

const DEFAULT_PHOTO_REJECTION_MESSAGE =
  'No pudimos leer tu palma con claridad. Tomá otra foto con buena luz, la mano completa visible y sin objetos encima.'

const QUALITY_REASON_MESSAGES: Record<string, string> = {
  mano_no_detectada: 'No se ve tu palma en la foto. Acercá la mano abierta y mostrala completa.',
  foto_borrosa_o_lejana: 'La foto se ve borrosa o la mano está lejos. Apoyá la mano y enfocá con calma.',
  iluminacion_extrema: 'La luz es muy fuerte o demasiado tenue. Buscá una luz suave y pareja.',
  analisis_no_disponible: 'No pudimos analizar la foto. Probá con otra imagen de tu palma.',
}

function translateQualityReasons(reasons: unknown): string[] {
  if (!Array.isArray(reasons)) {
    return []
  }

  const messages: string[] = []
  for (const reason of reasons) {
    if (typeof reason !== 'string') {
      continue
    }
    let message = QUALITY_REASON_MESSAGES[reason]
    if (!message && /^lineas_incompletas_\d+de\d+$/.test(reason)) {
      message = 'No se distinguen todas las líneas de tu palma. Abrí bien la mano, evitá sombras y volvé a intentar.'
    }
    if (message && !messages.includes(message)) {
      messages.push(message)
    }
  }
  return messages
}

function parsePhotoRejection(detail: unknown): PhotoRejection | null {
  if (typeof detail !== 'object' || detail === null) {
    return null
  }
  const record = detail as { error?: unknown; message?: unknown; reasons?: unknown }
  if (record.error !== 'photo_not_apt') {
    return null
  }
  return {
    message:
      typeof record.message === 'string' && record.message.trim()
        ? record.message
        : DEFAULT_PHOTO_REJECTION_MESSAGE,
    reasons: translateQualityReasons(record.reasons),
  }
}

export function TeaserPage() {
  const { orderId } = useParams<{ orderId: string }>()
  const location = useLocation()
  const navigate = useNavigate()
  const { user, isLoading: isAuthLoading, openAuthModal } = useAuth()
  const navigationState = location.state as { inputType?: string; experienceSlug?: string } | null
  const navigationInputType = navigationState?.inputType
  const navigationExperienceSlug = navigationState?.experienceSlug
  const validOrderId = isValidUuid(orderId)

  const [status, setStatus] = useState<TeaserStatus>('loading')
  const [teaser, setTeaser] = useState('')
  const [errorMessage, setErrorMessage] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [offer, setOffer] = useState<{ price: number; currency: string } | null>(null)
  const [experienceInputType, setExperienceInputType] = useState<string | undefined>(navigationInputType)
  const [experienceSlug, setExperienceSlug] = useState<string | undefined>(navigationExperienceSlug)
  const [photoRejection, setPhotoRejection] = useState<PhotoRejection | null>(null)
  const [qualityWarning, setQualityWarning] = useState('')

  const requestRef = useRef<{ key: string; promise: Promise<TeaserResponse> } | null>(null)

  const isTextExperience = (navigationInputType ?? experienceInputType) === 'text'
  const retakePath = `/experiencia/${encodeURIComponent(experienceSlug || 'lectura-de-manos')}`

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
    setPhotoRejection(null)
    setQualityWarning('')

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
        if (data.experience?.slug) {
          setExperienceSlug(data.experience.slug)
        }
        setQualityWarning(data.quality_warning && data.quality_message ? data.quality_message : '')
        setStatus('ready')
      })
      .catch((error: unknown) => {
        if (!active) {
          return
        }
        if (error instanceof ApiError && error.status === 422) {
          const rejection = parsePhotoRejection(error.rawDetail)
          if (rejection) {
            setPhotoRejection(rejection)
            setStatus('rejected')
            return
          }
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
            className="inline-flex items-center gap-2 rounded-sm border border-orathum-copper/20 bg-orathum-copper/5 px-3.5 py-1.5 text-[0.68rem] font-semibold uppercase tracking-[0.26em] text-orathum-copper-deep"
          >
            <span className="h-px w-7 bg-orathum-copper" aria-hidden="true" />
            Paso 2 de 3 · Tu primera señal
          </motion.p>

          <motion.h1
            variants={fadeUp}
            className="mx-auto mt-5 max-w-2xl text-balance font-display text-4xl font-medium leading-[0.98] tracking-[-0.02em] text-orathum-graphite sm:text-5xl lg:text-6xl"
          >
            Tu primera señal
            <br />
            <span className="italic text-orathum-graphite">ya está aquí.</span>
          </motion.h1>

          <motion.figure
            variants={fadeUp}
            className="relative mt-10 overflow-hidden rounded-xl border border-orathum-stone bg-orathum-ivory px-6 py-12 shadow-paper sm:px-14 sm:py-16"
          >
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -top-24 left-1/2 h-56 w-56 -translate-x-1/2 rounded-full bg-orathum-copper-light/10 blur-3xl"
            />
            <Quote
              className="mx-auto h-8 w-8 text-orathum-copper-deep/40"
              strokeWidth={1}
              aria-hidden="true"
            />
            <blockquote className="relative mt-5">
              <p className="text-balance font-display text-3xl italic leading-tight text-orathum-graphite sm:text-4xl lg:text-5xl">
                “{teaser}”
              </p>
            </blockquote>
            <figcaption className="relative mt-7 flex items-center justify-center gap-2 text-[0.65rem] font-semibold uppercase tracking-[0.24em] text-orathum-graphite/55">
              <span className="h-1 w-1 rounded-full bg-orathum-copper-deep/70" aria-hidden="true" />
              {isTextExperience ? 'Interpretación simbólica de tus datos' : 'Interpretación simbólica de tu fotografía'}
              <span className="h-1 w-1 rounded-full bg-orathum-copper-deep/70" aria-hidden="true" />
            </figcaption>
          </motion.figure>

          {qualityWarning && (
            <motion.div
              variants={fadeUp}
              role="status"
              className="mx-auto mt-6 flex max-w-2xl flex-col items-center gap-2 rounded-xl border border-orathum-copper/25 bg-orathum-copper/5 px-4 py-3 text-center text-xs leading-6 text-orathum-graphite/70 sm:flex-row sm:justify-between sm:text-left"
            >
              <p className="flex items-start gap-2">
                <AlertCircle
                  className="mt-1 h-4 w-4 shrink-0 text-orathum-copper-deep/70"
                  strokeWidth={1.6}
                  aria-hidden="true"
                />
                <span>{qualityWarning}</span>
              </p>
              <Link
                to={retakePath}
                className="inline-flex min-h-11 shrink-0 items-center gap-1.5 font-semibold text-orathum-copper-deep underline decoration-orathum-copper/40 underline-offset-4 transition-colors hover:text-orathum-plum focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory"
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                Tomar otra foto
              </Link>
            </motion.div>
          )}

          <motion.section
            variants={fadeUp}
            aria-labelledby="unlock-title"
            className="mx-auto mt-8 max-w-2xl text-left"
          >
            <div className="text-center">
              <p className="text-[0.65rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-deep/60">
                Paso 3 de 3 · Lectura completa
              </p>
              <h2
                id="unlock-title"
                className="mt-2 font-display text-3xl font-medium leading-tight text-orathum-graphite sm:text-4xl"
              >
                Lo que esta frase apenas roza.
              </h2>
              <p className="mx-auto mt-3 max-w-xl text-sm leading-7 text-orathum-graphite/65">
                {isTextExperience
                  ? 'La lectura completa profundiza en tus números y te entrega una interpretación más amplia junto a un consejo simbólico para este momento. Es un pago único, sin suscripciones.'
                  : 'La lectura completa profundiza en tus trazos y te entrega una interpretación más amplia junto a un consejo simbólico para este momento. Es un pago único, sin suscripciones.'}
              </p>
            </div>

            {offer && (
              <motion.div
                variants={fadeUp}
                className="mt-8 flex flex-col items-center gap-5 rounded-xl border border-orathum-copper/30 bg-orathum-plum p-5 text-center backdrop-blur-xl sm:flex-row sm:p-6 sm:text-left"
              >
                <GuardianFrame src="/guardian.png" size="md" alt="" className="shrink-0" />
                <div className="min-w-0 flex-1">
                  <p className="text-[0.62rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-light">
                    Tu lectura completa
                  </p>
                  <p className="mt-1 font-display text-3xl font-medium leading-none text-orathum-copper-light sm:text-4xl">
                    {formatPrice(offer.price, offer.currency)}
                  </p>
                  <p className="mt-2 text-sm leading-6 text-orathum-ivory/70">
                    Pago único, sin suscripciones. Incluye tu lectura extendida y un consejo simbólico.
                  </p>
                </div>
              </motion.div>
            )}

            <div className="mt-5">
              {isAuthLoading ? (
                <p className="rounded-xl border border-orathum-stone/40 bg-orathum-stone/20 px-5 py-6 text-center text-sm text-orathum-graphite/65">
                  Verificando tu sesión...
                </p>
              ) : !user ? (
                <div className="rounded-xl border border-orathum-stone/40 bg-orathum-stone/20 p-6 text-center backdrop-blur-xl sm:p-8">
                  <p className="mx-auto max-w-md text-sm leading-7 text-orathum-graphite/65">
                    Ingresa con tu cuenta para pagar y revelar tu lectura completa. Así conservas tu historial y
                    puedes recuperar tus lecturas desde cualquier dispositivo.
                  </p>
                  <button
                    type="button"
                    onClick={openAuthModal}
                    className="mt-5 inline-flex min-h-11 w-full items-center justify-center gap-2.5 rounded-sm bg-orathum-copper-deep px-5 py-4 text-sm font-semibold leading-tight tracking-wide text-orathum-ivory shadow-paper transition-colors hover:bg-orathum-plum focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:w-auto"
                  >
                    <LockKeyhole className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>Ingresar para revelar lectura completa</span>
                  </button>
                  <p className="mt-3 text-xs leading-5 text-orathum-graphite/55">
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
                <p className="rounded-xl border border-orathum-stone/40 bg-orathum-stone/20 px-5 py-6 text-center text-sm text-orathum-graphite/65">
                  Preparando el formulario de pago...
                </p>
              )}
            </div>

            <p className="mt-5 flex items-center justify-center gap-2 text-center text-xs leading-5 text-orathum-graphite/55">
              <ShieldCheck className="h-4 w-4 shrink-0 text-orathum-copper-deep/60" aria-hidden="true" />
              Pago único y seguro con Mercado Pago
            </p>
          </motion.section>

          <motion.p variants={fadeUp} className="mt-7 text-xs leading-6 text-orathum-graphite/55">
            Tu primera señal ya es tuya. La lectura completa es opcional y solo se genera después de confirmar el pago.
          </motion.p>
        </motion.div>
      )}

      {status === 'rejected' && photoRejection && (
        <div role="alert" className="mx-auto flex min-h-[58vh] max-w-2xl flex-col items-center justify-center text-center">
          <span className="flex h-14 w-14 items-center justify-center rounded-full border border-orathum-copper/20 bg-orathum-copper/5 text-orathum-copper-deep">
            <AlertCircle className="h-6 w-6" strokeWidth={1.5} aria-hidden="true" />
          </span>
          <p className="mt-6 text-[0.68rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-deep/65">
            Necesitamos otra foto
          </p>
          <h1 className="mt-4 text-balance font-display text-4xl font-medium text-orathum-graphite sm:text-5xl">
            No pudimos leer tu palma con claridad.
          </h1>
          <p className="mt-4 max-w-md text-pretty text-sm leading-7 text-orathum-graphite/65">
            {photoRejection.message}
          </p>
          {photoRejection.reasons.length > 0 && (
            <ul className="mt-5 max-w-md space-y-2 text-left text-sm leading-6 text-orathum-graphite/75">
              {photoRejection.reasons.map((reason) => (
                <li key={reason} className="flex items-start gap-2.5">
                  <span
                    className="mt-2 h-1 w-1 shrink-0 rounded-full bg-orathum-copper-deep/70"
                    aria-hidden="true"
                  />
                  <span>{reason}</span>
                </li>
              ))}
            </ul>
          )}
          <div className="mt-8 flex flex-col items-center gap-3 sm:flex-row">
            <button
              type="button"
              onClick={() => navigate(retakePath)}
                className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-sm bg-orathum-copper-deep px-5 py-3 text-sm font-semibold text-orathum-ivory transition-colors hover:bg-orathum-plum focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:w-auto"
            >
              <RotateCcw className="h-4 w-4" aria-hidden="true" />
              Volver a tomar foto
            </button>
            <Link
              to="/"
                className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-sm border border-orathum-stone/40 bg-orathum-stone/20 px-5 py-3 text-sm font-medium text-orathum-graphite/75 transition-colors hover:border-orathum-copper/40 hover:text-orathum-copper-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:w-auto"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              Volver al inicio
            </Link>
          </div>
        </div>
      )}

      {status === 'error' && (
        <div role="alert" className="mx-auto flex min-h-[58vh] max-w-2xl flex-col items-center justify-center text-center">
          <span className="flex h-14 w-14 items-center justify-center rounded-full border border-orathum-copper/20 bg-orathum-copper/5 text-orathum-copper-deep">
            <AlertCircle className="h-6 w-6" strokeWidth={1.5} aria-hidden="true" />
          </span>
          <p className="mt-6 text-[0.68rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-deep/65">
            La señal se interrumpió
          </p>
          <h1 className="mt-4 text-balance font-display text-4xl font-medium text-orathum-graphite sm:text-5xl">
            No pudimos mostrar tu primera señal.
          </h1>
          <p className="mt-4 max-w-md text-pretty text-sm leading-7 text-orathum-graphite/65">{errorMessage}</p>
          <div className="mt-8 flex flex-col items-center gap-3 sm:flex-row">
            {validOrderId && (
              <button
                type="button"
                onClick={() => setAttempt((value) => value + 1)}
              className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-sm bg-orathum-copper-deep px-5 py-3 text-sm font-semibold text-orathum-ivory transition-colors hover:bg-orathum-plum focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:w-auto"
              >
                <RotateCcw className="h-4 w-4" aria-hidden="true" />
                Intentar nuevamente
              </button>
            )}
            <Link
              to="/"
                className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-sm border border-orathum-stone/40 bg-orathum-stone/20 px-5 py-3 text-sm font-medium text-orathum-graphite/75 transition-colors hover:border-orathum-copper/40 hover:text-orathum-copper-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:w-auto"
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
