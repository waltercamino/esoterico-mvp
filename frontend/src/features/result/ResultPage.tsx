import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import {
  AlertCircle,
  ArrowLeft,
  Download,
  LoaderCircle,
  LockKeyhole,
  RotateCcw,
  Sparkles,
  Star,
} from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { ApiError, apiRequest } from '../../shared/lib/api'
import { getErrorMessage } from '../../shared/lib/errors'
import { formatReadingDate } from '../../shared/lib/format'
import { fadeUp, pageVariants, staggerContainer } from '../../shared/lib/motion'
import { orderImageUrl } from '../../shared/lib/orderImage'
import { parseReadingResult } from '../../shared/lib/reading'
import { isValidUuid, loadReadingFromSession, saveReadingToSession } from '../../shared/lib/session'
import { usePageTitle } from '../../shared/lib/usePageTitle'
import { useAuth } from '../../shared/ui/AuthController'
import { LoadingRitual } from '../../shared/ui/LoadingRitual'
import type { ProcessOrderResponse } from '../../shared/types/api'
import { PalmVisualOverlay } from './PalmVisualOverlay'

type ResultState =
  | { phase: 'loading' }
  | { phase: 'ready'; payload: ProcessOrderResponse }
  | { phase: 'error'; message: string; locked: boolean; canRetry: boolean }

function buildDownloadFileName(orderId: string, recipientName: string) {
  const slug = recipientName
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 40)
  return `lectura-orathum${slug ? `-${slug}` : ''}-${orderId.slice(0, 8)}.png`
}

export function ResultPage() {
  const { orderId } = useParams<{ orderId: string }>()
  const { user } = useAuth()
  const validOrderId = isValidUuid(orderId)

  const [attempt, setAttempt] = useState(0)
  const [state, setState] = useState<ResultState>(() => {
    if (validOrderId && orderId) {
      const cached = loadReadingFromSession(orderId)
      if (cached) {
        return { phase: 'ready', payload: cached }
      }
    }
    return { phase: 'loading' }
  })
  const [isSaving, setIsSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)

  const requestRef = useRef<{ key: string; promise: Promise<ProcessOrderResponse> } | null>(null)
  const resultCardRef = useRef<HTMLElement | null>(null)
  const headingRef = useRef<HTMLHeadingElement | null>(null)

  usePageTitle(state.phase === 'ready' ? 'Tu lectura completa' : 'Tu lectura')

  useEffect(() => {
    if (!validOrderId || !orderId) {
      setState({
        phase: 'error',
        message: 'El enlace de tu lectura no es válido o está incompleto.',
        locked: false,
        canRetry: false,
      })
      return
    }

    const cached = loadReadingFromSession(orderId)
    if (cached) {
      setState((previous) => (previous.phase === 'ready' ? previous : { phase: 'ready', payload: cached }))
      return
    }

    const key = `${orderId}:${attempt}`
    if (!requestRef.current || requestRef.current.key !== key) {
      requestRef.current = {
        key,
        promise: apiRequest<ProcessOrderResponse>(`/orders/${encodeURIComponent(orderId)}/process`, {
          method: 'POST',
        }),
      }
    }

    let active = true
    setState({ phase: 'loading' })

    requestRef.current.promise
      .then((payload) => {
        if (!active) {
          return
        }
        saveReadingToSession(orderId, payload)
        setState({ phase: 'ready', payload })
      })
      .catch((error: unknown) => {
        if (!active) {
          return
        }
        const locked = error instanceof ApiError && error.status === 409
        const canRetry =
          error instanceof ApiError && !locked && (error.status === 0 || error.status >= 500)
        setState({
          phase: 'error',
          message: getErrorMessage(error, 'No pudimos revelar tu lectura. Inténtalo nuevamente.'),
          locked,
          canRetry,
        })
      })

    return () => {
      active = false
    }
  }, [attempt, orderId, validOrderId])

  useEffect(() => {
    if (state.phase === 'ready') {
      headingRef.current?.focus({ preventScroll: true })
    }
  }, [state.phase])

  const reading = state.phase === 'ready' ? parseReadingResult(state.payload) : null
  const experienceInfo = state.phase === 'ready' ? state.payload.experience : undefined
  const isTextReading = experienceInfo?.input_type === 'text'
  const isImageReading = experienceInfo?.input_type === 'image'
  const visualAnalysis = state.phase === 'ready' ? state.payload.visual_analysis : undefined
  const numerology = state.phase === 'ready' ? state.payload.numerology_results : undefined
  const inputFullName =
    state.phase === 'ready' && typeof state.payload.input_data?.full_name === 'string'
      ? state.payload.input_data.full_name.trim()
      : ''
  const recipientName = inputFullName || user?.name?.trim() || ''
  const numerologyChips =
    isTextReading && numerology
      ? [
          { label: 'Camino de Vida', value: numerology.life_path },
          { label: 'Expresión', value: numerology.expression },
          { label: 'Alma', value: numerology.soul_urge },
          { label: 'Personalidad', value: numerology.personality },
        ]
      : []
  const developmentParagraphs = reading?.development
    ? reading.development
        .split(/\n+/)
        .map((paragraph) => paragraph.trim())
        .filter(Boolean)
    : []

  async function handleDownload() {
    const node = resultCardRef.current
    if (!node || isSaving || !validOrderId || !orderId) {
      return
    }

    setIsSaving(true)
    setSaveError(null)

    let clone: HTMLElement | null = null
    try {
      const width = node.offsetWidth
      const height = node.offsetHeight
      if (!width || !height) {
        throw new Error('No se pudo medir la tarjeta de lectura')
      }

      clone = node.cloneNode(true) as HTMLElement
      clone.setAttribute('aria-hidden', 'true')
      clone.style.position = 'fixed'
      clone.style.top = '0'
      clone.style.left = '-99999px'
      clone.style.width = `${width}px`
      clone.style.margin = '0'
      clone.style.overflow = 'visible'
      clone.style.background = '#E8E0D0'
      clone.style.backdropFilter = 'none'
      clone.style.setProperty('-webkit-backdrop-filter', 'none')
      clone.style.transform = 'none'
      clone.style.pointerEvents = 'none'
      document.body.appendChild(clone)

      const sanitizeBackground = (element: HTMLElement) => {
        element.style.backdropFilter = 'none'
        element.style.setProperty('-webkit-backdrop-filter', 'none')
        element.style.backgroundImage = 'none'
      }
      const problematicSelectors = [
        '[class*="backdrop-blur"]',
        '[class*="radial-gradient"]',
        '[class*="bg-gradient"]',
      ]
      problematicSelectors.forEach((selector) => {
        clone?.querySelectorAll<HTMLElement>(selector).forEach(sanitizeBackground)
      })
      if (clone.className && /radial-gradient|bg-gradient/.test(clone.className)) {
        sanitizeBackground(clone)
      }

      const photo = clone.querySelector<HTMLImageElement>('img[data-result-image]')
      if (photo) {
        try {
          const response = await fetch(orderImageUrl(orderId), { credentials: 'include' })
          if (response.ok) {
            const blob = await response.blob()
            const dataUrl = await new Promise<string>((resolve, reject) => {
              const reader = new FileReader()
              reader.onload = () => resolve(String(reader.result))
              reader.onerror = () => reject(reader.error ?? new Error('No se pudo leer la fotografía'))
              reader.readAsDataURL(blob)
            })
            await new Promise<void>((resolve) => {
              photo.onload = () => resolve()
              photo.onerror = () => resolve()
              photo.src = dataUrl
              if (photo.complete && photo.naturalWidth > 0) {
                resolve()
              }
            })
          }
        } catch (error) {
          console.warn('No se pudo precargar la fotografía para la descarga:', error)
        }
      }

      if (document.fonts?.ready) {
        await document.fonts.ready
      }
      await new Promise<void>((resolve) => {
        requestAnimationFrame(() => requestAnimationFrame(() => resolve()))
      })

      const { default: html2canvas } = await import('html2canvas')
      const canvas = await html2canvas(clone, {
        backgroundColor: '#E8E0D0',
        scale: 2,
        useCORS: true,
        logging: false,
        allowTaint: true,
        width,
        height,
      })

      const dataUrl = canvas.toDataURL('image/png')
      const link = document.createElement('a')
      link.href = dataUrl
      link.download = buildDownloadFileName(orderId, recipientName)
      document.body.appendChild(link)
      link.click()
      link.remove()
    } catch (error) {
      console.error('Error en descarga:', error)
      setSaveError('No pudimos guardar la imagen. Inténtalo nuevamente.')
    } finally {
      clone?.remove()
      setIsSaving(false)
    }
  }

  return (
    <motion.main
      variants={pageVariants}
      initial="initial"
      animate="animate"
      exit="exit"
      className="mx-auto w-full max-w-4xl px-5 pb-20 pt-2 sm:px-8 sm:pt-4"
    >
      {state.phase === 'ready' && reading && (
        <motion.div variants={staggerContainer} initial="hidden" animate="visible">
          <motion.div
            variants={fadeUp}
            className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between"
          >
            <div>
              <p className="inline-flex items-center gap-2 rounded-sm border border-orathum-copper/15 bg-orathum-copper/5 px-3.5 py-1.5 text-[0.68rem] font-semibold uppercase tracking-[0.26em] text-orathum-copper-deep">
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                ORATHUM · Lectura completa
              </p>
              <p className="mt-4 font-display text-3xl font-medium text-orathum-graphite sm:text-4xl">
                Tu mapa simbólico.
              </p>
            </div>
            <p className="max-w-xs text-sm leading-6 text-orathum-graphite/65 sm:text-right">
              Léela con calma. Vuelve a ella cuando necesites una nueva perspectiva.
            </p>
          </motion.div>

          <motion.div variants={fadeUp}>
            <article
              ref={resultCardRef}
              className="relative overflow-hidden rounded-xl border border-orathum-stone bg-orathum-ivory shadow-paper p-7 text-left sm:p-12 lg:p-14"
            >
              <header className="border-b border-orathum-stone pb-6">
                <div className="min-w-0">
                  <p className="font-display text-2xl font-medium leading-none tracking-[0.14em] text-orathum-graphite">ORATHUM</p>
                  <p className="mt-2 break-words text-[0.65rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-deep/60">
                    {experienceInfo?.name ?? 'Lectura de Manos'}
                  </p>
                  {recipientName && (
                    <p className="mt-1.5 break-words text-sm leading-5 text-orathum-graphite/65">
                      Lectura para {recipientName}
                    </p>
                  )}
                </div>
              </header>

              <section className="pt-10 text-center">
                <p className="text-[0.65rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-deep/55">
                  Tu frase de impacto
                </p>
                <h1
                  ref={headingRef}
                  tabIndex={-1}
                  className="mt-4 break-words text-balance font-display text-3xl font-medium italic leading-[1.12] text-orathum-graphite outline-none sm:text-4xl lg:text-5xl"
                >
                  “{reading.impactPhrase}”
                </h1>
              </section>

              <div
                aria-hidden="true"
                className="my-10 h-px bg-orathum-copper/30"
              />

              {numerologyChips.length > 0 && (
                <section aria-labelledby="numerology-numbers" className="mb-10">
                  <h2
                    id="numerology-numbers"
                    className="text-[0.65rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-deep/60"
                  >
                    Tus números
                  </h2>
                  <div className="mt-4 flex flex-wrap gap-3">
                    {numerologyChips.map((chip) => (
                      <div
                        key={chip.label}
                        className="flex min-w-[7.5rem] flex-1 flex-col gap-2 rounded-xl border border-orathum-stone bg-orathum-stone/25 px-4 py-4 text-center sm:min-w-[8.5rem]"
                      >
                        <span className="mx-auto rounded-full bg-orathum-stone/70 px-2.5 py-0.5 text-[0.58rem] font-semibold uppercase tracking-[0.18em] text-orathum-graphite/70">
                          {chip.label}
                        </span>
                        <span className="font-display text-3xl font-medium leading-none text-orathum-copper-deep">
                          {chip.value}
                        </span>
                      </div>
                    ))}
                  </div>
                </section>
              )}

              {isImageReading && visualAnalysis?.lines && orderId && (
                <PalmVisualOverlay
                  orderId={orderId}
                  analysis={visualAnalysis}
                  descriptions={reading.lineDescriptions}
                />
              )}

              {developmentParagraphs.length > 0 && (
                <section aria-labelledby="reading-development">
                  <h2
                    id="reading-development"
                    className="text-[0.65rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-deep/60"
                  >
                    {isTextReading ? 'Lo que los números revelan' : 'Lo que las líneas revelan'}
                  </h2>
                  <div className="mt-4 space-y-4 break-words text-[1.02rem] leading-8 text-orathum-graphite/80 sm:text-[1.08rem]">
                    {developmentParagraphs.map((paragraph, index) => (
                      <p key={`${index}-${paragraph.slice(0, 24)}`}>{paragraph}</p>
                    ))}
                  </div>
                </section>
              )}

              {reading.advice && (
                <section
                  aria-labelledby="reading-advice"
                  className="mt-10 rounded-xl border border-orathum-stone bg-orathum-stone/60 p-6 sm:p-7"
                >
                  <div className="flex items-center gap-2">
                    <Star className="h-3.5 w-3.5 text-orathum-copper-deep/75" aria-hidden="true" />
                    <h2
                      id="reading-advice"
                      className="text-[0.65rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-deep"
                    >
                      Consejo simbólico
                    </h2>
                  </div>
                  <p className="mt-3 break-words text-balance font-display text-2xl italic leading-snug text-orathum-graphite/80 sm:text-[1.75rem]">
                    {reading.advice}
                  </p>
                </section>
              )}

              <footer className="mt-10 flex flex-col gap-2 border-t border-orathum-stone pt-5 text-xs leading-5 text-orathum-graphite/55 sm:flex-row sm:items-center sm:justify-between">
                <p>Una lectura simbólica para acompañarte, no una verdad absoluta.</p>
                <p className="whitespace-nowrap">{formatReadingDate(new Date())}</p>
              </footer>
            </article>
          </motion.div>

          <motion.div variants={fadeUp} className="mt-8 flex flex-col items-center gap-3">
            <button
              type="button"
              onClick={handleDownload}
              disabled={isSaving}
              aria-busy={isSaving}
              className="inline-flex min-h-11 w-full items-center justify-center gap-2.5 rounded-sm bg-orathum-copper-deep px-6 py-4 text-sm font-semibold tracking-wide text-orathum-ivory shadow-paper transition-colors hover:bg-orathum-plum disabled:cursor-not-allowed disabled:opacity-70 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:w-auto"
            >
              {isSaving ? (
                <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <Download className="h-4 w-4" aria-hidden="true" />
              )}
              {isSaving ? 'Guardando tu lectura...' : 'Guardar mi lectura'}
            </button>
            {saveError && (
              <p
                role="alert"
                className="flex items-center gap-2 rounded-xl border border-orathum-burgundy/60 bg-orathum-burgundy/20 px-4 py-2 text-sm text-orathum-graphite"
              >
                <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
                {saveError}
              </p>
            )}
            <p className="text-center text-xs leading-5 text-orathum-graphite/55">
              Se descargará como una imagen PNG lista para guardar o compartir.
            </p>
            <Link
              to="/"
              className="mt-2 inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-sm px-4 py-2 text-sm text-orathum-graphite/65 transition-colors hover:text-orathum-copper-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:w-auto"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              Volver al inicio
            </Link>
          </motion.div>
        </motion.div>
      )}

      {state.phase === 'error' && (
        <div
          role="alert"
          className="mx-auto flex min-h-[58vh] max-w-2xl flex-col items-center justify-center text-center"
        >
          <span className="flex h-14 w-14 items-center justify-center rounded-full border border-orathum-copper/20 bg-orathum-copper/5 text-orathum-copper-deep">
            {state.locked ? (
              <LockKeyhole className="h-6 w-6" strokeWidth={1.5} aria-hidden="true" />
            ) : (
              <AlertCircle className="h-6 w-6" strokeWidth={1.5} aria-hidden="true" />
            )}
          </span>
          <p className="mt-6 text-[0.68rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-deep/65">
            {state.locked ? 'Paso pendiente' : 'La lectura se interrumpió'}
          </p>
          <h1 className="mt-4 text-balance font-display text-4xl font-medium text-orathum-graphite sm:text-5xl">
            {state.locked ? 'Tu lectura aún está velada.' : 'No pudimos revelar tu lectura.'}
          </h1>
          <p className="mt-4 max-w-md text-pretty text-sm leading-7 text-orathum-graphite/65">{state.message}</p>
          {state.locked && (
            <p className="mt-3 max-w-md text-pretty text-xs leading-6 text-orathum-graphite/55">
              Si ya realizaste el pago, la confirmación puede demorar unos instantes. Vuelve al paso anterior para
              revisarlo.
            </p>
          )}
          <div className="mt-8 flex flex-col items-center gap-3 sm:flex-row">
            {state.canRetry && (
              <button
                type="button"
                onClick={() => setAttempt((value) => value + 1)}
                className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-sm bg-orathum-copper-deep px-5 py-3 text-sm font-semibold text-orathum-ivory transition-colors hover:bg-orathum-plum focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:w-auto"
              >
                <RotateCcw className="h-4 w-4" aria-hidden="true" />
                Intentar nuevamente
              </button>
            )}
            {state.locked && validOrderId && orderId && (
              <Link
                to={`/teaser/${orderId}`}
                className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-sm bg-orathum-copper-deep px-5 py-3 text-sm font-semibold text-orathum-ivory transition-colors hover:bg-orathum-plum focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:w-auto"
              >
                <LockKeyhole className="h-4 w-4" aria-hidden="true" />
                Revisar el pago
              </Link>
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
        {state.phase === 'loading' && (
          <LoadingRitual
            title="Tejiendo tu lectura completa"
            subtitle="Estamos interpretando tu información. Esto puede tomar unos segundos."
          />
        )}
      </AnimatePresence>
    </motion.main>
  )
}
