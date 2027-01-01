import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent, DragEvent, FormEvent, ReactNode } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  ImagePlus,
  LockKeyhole,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  X,
} from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ApiError, apiRequest } from '../../shared/lib/api'
import { getErrorMessage } from '../../shared/lib/errors'
import { formatFileSize } from '../../shared/lib/format'
import { fadeUp, pageVariants, staggerContainer } from '../../shared/lib/motion'
import { usePageTitle } from '../../shared/lib/usePageTitle'
import { IntroBubble } from '../../shared/ui/IntroBubble'
import { LoadingRitual } from '../../shared/ui/LoadingRitual'
import type { CreateOrderResponse, ExperienceDetail, Order } from '../../shared/types/api'

const ACCEPTED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp']
const MAX_IMAGE_BYTES = 5 * 1024 * 1024
const INTRO_EXPERIENCES = new Set(['lectura-de-manos', 'numerologia'])

const getIntroVideo = (slug: string) => {
  if (slug === 'numerologia') {
    return '/welcome-numerology.mp4'
  }
  return '/welcome-ritual.mp4'
}

type LoadState = 'loading' | 'ready' | 'notFound' | 'error'

export function ExperiencePage() {
  const { slug = '' } = useParams<{ slug: string }>()
  const navigate = useNavigate()

  const [experience, setExperience] = useState<ExperienceDetail | null>(null)
  const [loadState, setLoadState] = useState<LoadState>('loading')
  const [loadError, setLoadError] = useState('')

  const [file, setFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [dragActive, setDragActive] = useState(false)
  const [validationError, setValidationError] = useState<string | null>(null)
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const [fullName, setFullName] = useState('')
  const [birthDate, setBirthDate] = useState('')
  const [showIntro, setShowIntro] = useState(() => INTRO_EXPERIENCES.has(slug))

  const dragDepth = useRef(0)

  const isTextExperience = experience?.input_type === 'text'

  usePageTitle(experience?.name ?? 'Tu lectura')

  useEffect(() => {
    setShowIntro(INTRO_EXPERIENCES.has(slug))
  }, [slug])

  useEffect(() => {
    if (!slug) {
      setLoadState('notFound')
      return
    }

    let active = true
    setLoadState('loading')
    setLoadError('')

    apiRequest<ExperienceDetail>(`/experiences/${encodeURIComponent(slug)}`)
      .then((data) => {
        if (!active) {
          return
        }
        setExperience(data)
        setLoadState('ready')
      })
      .catch((error: unknown) => {
        if (!active) {
          return
        }
        if (error instanceof ApiError && error.status === 404) {
          setLoadState('notFound')
          return
        }
        setLoadError(getErrorMessage(error, 'No pudimos abrir esta experiencia. Inténtalo nuevamente.'))
        setLoadState('error')
      })

    return () => {
      active = false
    }
  }, [slug])

  useEffect(() => {
    if (!previewUrl) {
      return
    }
    return () => {
      URL.revokeObjectURL(previewUrl)
    }
  }, [previewUrl])

  const introVisible = showIntro && INTRO_EXPERIENCES.has(slug)

  const renderWithIntro = (content: ReactNode) => (
    <>
      {introVisible && (
        <IntroBubble
          key={slug}
          src={getIntroVideo(slug)}
          onClose={() => setShowIntro(false)}
        />
      )}
      <div
        aria-hidden={introVisible || undefined}
        className={
          introVisible
            ? 'pointer-events-none select-none opacity-60 blur-sm transition-all duration-500'
            : 'transition-all duration-500'
        }
      >
        {content}
      </div>
    </>
  )

  function rejectSelection(message: string) {
    setFile(null)
    setPreviewUrl(null)
    setValidationError(message)
  }

  function selectFile(candidate: File | undefined) {
    if (!candidate) {
      return
    }

    setValidationError(null)
    setSubmitError(null)

    if (!ACCEPTED_IMAGE_TYPES.includes(candidate.type)) {
      rejectSelection('Formato no compatible. Elige una imagen JPG, PNG o WEBP.')
      return
    }
    if (candidate.size === 0) {
      rejectSelection('El archivo está vacío. Elige otra fotografía.')
      return
    }
    if (candidate.size > MAX_IMAGE_BYTES) {
      rejectSelection('La imagen supera el límite de 5 MB. Elige una más liviana.')
      return
    }

    setFile(candidate)
    setPreviewUrl(URL.createObjectURL(candidate))
  }

  function handleFileInput(event: ChangeEvent<HTMLInputElement>) {
    const candidate = event.target.files?.[0]
    event.target.value = ''
    selectFile(candidate)
  }

  function clearSelection() {
    setFile(null)
    setPreviewUrl(null)
    setValidationError(null)
    setSubmitError(null)
  }

  function handleDragEnter(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault()
    dragDepth.current += 1
    setDragActive(true)
  }

  function handleDragOver(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault()
    if (event.dataTransfer) {
      event.dataTransfer.dropEffect = 'copy'
    }
  }

  function handleDragLeave(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault()
    dragDepth.current = Math.max(0, dragDepth.current - 1)
    if (dragDepth.current === 0) {
      setDragActive(false)
    }
  }

  function handleDrop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault()
    dragDepth.current = 0
    setDragActive(false)
    selectFile(event.dataTransfer.files?.[0])
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!experience || isSubmitting) {
      return
    }

    if (isTextExperience) {
      const trimmedName = fullName.trim()
      const trimmedDate = birthDate.trim()

      if (!trimmedName) {
        setValidationError('Escribe tu nombre completo para continuar.')
        return
      }
      if (!/^\d{4}-\d{2}-\d{2}$/.test(trimmedDate)) {
        setValidationError('Indica tu fecha de nacimiento con formato AAAA-MM-DD.')
        return
      }

      setValidationError(null)
      setSubmitError(null)
      setIsSubmitting(true)

      try {
        const created = await apiRequest<CreateOrderResponse>('/orders/', {
          method: 'POST',
          body: JSON.stringify({
            experience_id: experience.id,
            input_data: { full_name: trimmedName, birth_date: trimmedDate },
          }),
        })

        navigate(`/teaser/${created.order_id}`, { state: { inputType: 'text', experienceSlug: slug } })
      } catch (error) {
        setSubmitError(getErrorMessage(error, 'No pudimos preparar tu lectura. Inténtalo nuevamente.'))
        setIsSubmitting(false)
      }
      return
    }

    const trimmedName = fullName.trim()
    if (!trimmedName) {
      setValidationError('Escribe tu nombre para continuar.')
      return
    }
    if (!file) {
      setValidationError('Elige una fotografía de tu mano para continuar.')
      return
    }

    setValidationError(null)
    setSubmitError(null)
    setIsSubmitting(true)

    try {
      const created = await apiRequest<CreateOrderResponse>('/orders/', {
        method: 'POST',
        body: JSON.stringify({
          experience_id: experience.id,
          input_data: { full_name: trimmedName },
        }),
      })

      const formData = new FormData()
      formData.append('file', file)
      await apiRequest<Order>(`/orders/${created.order_id}/upload`, {
        method: 'POST',
        body: formData,
      })

      navigate(`/teaser/${created.order_id}`, { state: { inputType: 'image', experienceSlug: slug } })
    } catch (error) {
      setSubmitError(getErrorMessage(error, 'No pudimos preparar tu lectura. Inténtalo nuevamente.'))
      setIsSubmitting(false)
    }
  }

  if (loadState === 'loading') {
    return renderWithIntro(
      <motion.main
        variants={pageVariants}
        initial="initial"
        animate="animate"
        exit="exit"
        className="mx-auto w-full max-w-6xl px-5 pb-20 pt-6 sm:px-8"
      >
        <p role="status" className="sr-only">
          Cargando experiencia...
        </p>
        <div aria-hidden="true" className="animate-pulse">
          <div className="h-4 w-32 rounded-sm bg-orathum-stone/30" />
          <div className="mt-10 grid gap-12 lg:grid-cols-2 lg:gap-16">
            <div>
              <div className="h-4 w-24 rounded-sm bg-orathum-stone/30" />
              <div className="mt-6 h-16 w-4/5 rounded-xl bg-orathum-stone/30" />
              <div className="mt-4 h-4 w-full rounded-sm bg-orathum-stone/20" />
              <div className="mt-3 h-4 w-11/12 rounded-sm bg-orathum-stone/20" />
              <div className="mt-3 h-4 w-3/5 rounded-sm bg-orathum-stone/20" />
              <div className="mt-10 h-24 w-full max-w-md rounded-xl bg-orathum-stone/20" />
            </div>
            <div className="h-[28rem] rounded-xl border border-orathum-stone/30 bg-orathum-stone/20" />
          </div>
        </div>
      </motion.main>
    )
  }

  if (loadState === 'notFound') {
    return renderWithIntro(
      <motion.main
        variants={pageVariants}
        initial="initial"
        animate="animate"
        exit="exit"
        className="mx-auto flex min-h-[60vh] w-full max-w-2xl flex-col items-center justify-center px-5 pb-20 text-center sm:px-8"
      >
        <span className="flex h-14 w-14 items-center justify-center rounded-full border border-orathum-copper/20 bg-orathum-copper/5 text-orathum-copper-deep">
          <AlertCircle className="h-6 w-6" strokeWidth={1.5} aria-hidden="true" />
        </span>
        <p className="mt-6 text-[0.68rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-deep/65">
          Experiencia no disponible
        </p>
        <h1 className="mt-4 text-balance font-display text-4xl font-medium text-orathum-graphite sm:text-5xl">
          Este sendero aún no está disponible.
        </h1>
        <p className="mt-4 max-w-md text-pretty text-sm leading-7 text-orathum-graphite/65">
          Puede que la experiencia haya cambiado de nombre o ya no esté activa. Vuelve al inicio para descubrir lo que
          sí está abierto para ti.
        </p>
        <Link
          to="/"
          className="mt-8 inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-sm border border-orathum-stone/40 bg-orathum-stone/20 px-5 py-3 text-sm font-medium text-orathum-graphite/75 transition-colors hover:border-orathum-copper/40 hover:text-orathum-copper-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:w-auto"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Volver al inicio
        </Link>
      </motion.main>
    )
  }

  if (loadState === 'error' || !experience) {
    return renderWithIntro(
      <motion.main
        variants={pageVariants}
        initial="initial"
        animate="animate"
        exit="exit"
        className="mx-auto flex min-h-[60vh] w-full max-w-2xl flex-col items-center justify-center px-5 pb-20 text-center sm:px-8"
      >
        <span className="flex h-14 w-14 items-center justify-center rounded-full border border-orathum-copper/20 bg-orathum-copper/5 text-orathum-copper-deep">
          <AlertCircle className="h-6 w-6" strokeWidth={1.5} aria-hidden="true" />
        </span>
        <p className="mt-6 text-[0.68rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-deep/65">
          Algo interrumpió el ritual
        </p>
        <h1 className="mt-4 text-balance font-display text-4xl font-medium text-orathum-graphite sm:text-5xl">
          No pudimos abrir esta experiencia.
        </h1>
        <p role="alert" className="mt-4 max-w-md text-pretty text-sm leading-7 text-orathum-graphite/65">
          {loadError}
        </p>
        <Link
          to="/"
          className="mt-8 inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-sm border border-orathum-stone/40 bg-orathum-stone/20 px-5 py-3 text-sm font-medium text-orathum-graphite/75 transition-colors hover:border-orathum-copper/40 hover:text-orathum-copper-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:w-auto"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Volver al inicio
        </Link>
      </motion.main>
    )
  }

  return renderWithIntro(
    <motion.main
      variants={pageVariants}
      initial="initial"
      animate="animate"
      exit="exit"
      className="mx-auto w-full max-w-6xl px-5 pb-20 pt-2 sm:px-8 sm:pt-4"
    >
      <Link
        to="/"
        className="inline-flex min-h-11 items-center gap-2 rounded-sm text-sm text-orathum-graphite/65 transition-colors hover:text-orathum-copper-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Volver al inicio
      </Link>

      <div className="mt-8 grid items-start gap-12 lg:grid-cols-[0.95fr_1.05fr] lg:gap-16">
        <motion.section
          variants={staggerContainer}
          initial="hidden"
          animate="visible"
          className="lg:pt-4"
          aria-labelledby="experience-title"
        >
          <motion.p
            variants={fadeUp}
            className="inline-flex items-center gap-2 rounded-sm border border-orathum-copper/20 bg-orathum-copper/5 px-3.5 py-1.5 text-[0.68rem] font-semibold uppercase tracking-[0.26em] text-orathum-copper-deep"
          >
            <span className="h-px w-7 bg-orathum-copper" aria-hidden="true" />
            Experiencia
          </motion.p>

          <motion.h1
            id="experience-title"
            variants={fadeUp}
            className="mt-5 text-balance font-display text-5xl font-medium leading-[0.95] tracking-[-0.02em] text-orathum-graphite sm:text-6xl lg:text-7xl"
          >
            {experience.name}
          </motion.h1>

          <motion.p
            variants={fadeUp}
            className="mt-6 max-w-xl text-pretty text-base leading-8 text-orathum-graphite/70 sm:text-lg"
          >
            {experience.description}
          </motion.p>

          <motion.div
            variants={fadeUp}
            className="mt-8 flex max-w-md items-center gap-5 rounded-xl border border-orathum-copper/15 bg-orathum-stone/50 p-5"
          >
            <div>
              <p className="text-[0.65rem] font-semibold uppercase tracking-[0.24em] text-orathum-copper-deep/75">
                Primera señal
              </p>
              <p className="mt-1 font-display text-4xl text-orathum-graphite">Gratis</p>
            </div>
            <div className="h-12 w-px bg-orathum-copper/15" aria-hidden="true" />
            <p className="text-sm leading-6 text-orathum-graphite/65">
              Primero recibes una frase gratis. La lectura completa es opcional y verás su oferta antes de pagar.
            </p>
          </motion.div>

          <motion.ul variants={fadeUp} className="mt-8 space-y-3 text-sm text-orathum-graphite/75">
            {[
              'Primera revelación gratuita, sin registro',
              'Pago único y seguro a través de Mercado Pago',
              'Tu lectura completa queda lista en segundos',
            ].map((item) => (
              <li key={item} className="flex items-start gap-3">
                <CheckCircle2
                  className="mt-0.5 h-4 w-4 shrink-0 text-orathum-copper-deep/70"
                  strokeWidth={1.7}
                  aria-hidden="true"
                />
                <span>{item}</span>
              </li>
            ))}
          </motion.ul>

          <motion.p variants={fadeUp} className="mt-8 max-w-md text-xs leading-5 text-orathum-graphite/60">
            {isTextExperience
              ? 'Tus datos se usan únicamente para generar esta lectura y no se comparten con terceros. Esta experiencia es simbólica y no reemplaza asesoramiento médico, legal ni financiero.'
              : 'Tu fotografía se procesa con proveedores de inteligencia artificial (Gemini, Groq u OpenRouter) para generar esta lectura y se conserva según nuestra política de retención de 90 días. Esta experiencia es simbólica y no reemplaza asesoramiento médico, legal ni financiero.'}
          </motion.p>
        </motion.section>

        <motion.section
          variants={fadeUp}
          initial="hidden"
          animate="visible"
          aria-labelledby="upload-title"
          className="relative"
        >
          <div className="relative overflow-hidden rounded-xl border border-orathum-stone bg-orathum-stone/50 p-6 shadow-paper sm:p-8">
            <div className="relative mb-6 flex items-start justify-between gap-4">
              <div>
                <p className="text-[0.65rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-deep/60">
                  Paso 1 de 3
                </p>
                <h2 id="upload-title" className="mt-2 font-display text-3xl font-medium text-orathum-graphite sm:text-4xl">
                  {isTextExperience ? 'Completa tus datos' : 'Sube tu fotografía'}
                </h2>
              </div>
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-orathum-copper/15 bg-orathum-copper/5 text-orathum-copper-deep">
                <LockKeyhole className="h-4 w-4" strokeWidth={1.6} aria-hidden="true" />
              </span>
            </div>

            <form onSubmit={handleSubmit} noValidate aria-busy={isSubmitting} className="relative">
              {isTextExperience ? (
                <div className="space-y-5">
                  <div>
                    <label
                      htmlFor="full-name"
                      className="text-[0.65rem] font-semibold uppercase tracking-[0.24em] text-orathum-copper-deep"
                    >
                      Nombre completo
                    </label>
                    <input
                      id="full-name"
                      type="text"
                      value={fullName}
                      onChange={(event) => setFullName(event.target.value)}
                      placeholder="Como aparece en tu acta de nacimiento"
                      autoComplete="name"
                      className="mt-2 w-full rounded-xl border border-orathum-stone bg-orathum-ivory px-4 py-3 text-base text-orathum-graphite placeholder:text-orathum-graphite/40 focus:border-orathum-copper focus:ring-2 focus:ring-orathum-copper/30"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="birth-date"
                      className="text-[0.65rem] font-semibold uppercase tracking-[0.24em] text-orathum-copper-deep"
                    >
                      Fecha de nacimiento
                    </label>
                    <input
                      id="birth-date"
                      type="date"
                      value={birthDate}
                      onChange={(event) => setBirthDate(event.target.value)}
                      className="mt-2 w-full rounded-xl border border-orathum-stone bg-orathum-ivory px-4 py-3 text-base text-orathum-graphite focus:border-orathum-copper focus:ring-2 focus:ring-orathum-copper/30"
                    />
                    <p id="birth-help" className="mt-2 text-sm leading-6 text-orathum-graphite/65">
                      Usaremos tu nombre y fecha de nacimiento para calcular tus números.
                    </p>
                  </div>
                </div>
              ) : (
                <>
                  <div className="mb-5">
                    <label
                      htmlFor="full-name"
                      className="text-[0.65rem] font-semibold uppercase tracking-[0.24em] text-orathum-copper-deep"
                    >
                      Nombre completo
                    </label>
                    <input
                      id="full-name"
                      type="text"
                      value={fullName}
                      onChange={(event) => setFullName(event.target.value)}
                      placeholder="¿Cómo querés que te llamemos?"
                      autoComplete="name"
                      className="mt-2 w-full rounded-xl border border-orathum-stone bg-orathum-ivory px-4 py-3 text-base text-orathum-graphite placeholder:text-orathum-graphite/40 focus:border-orathum-copper focus:ring-2 focus:ring-orathum-copper/30"
                    />
                    <p className="mt-2 text-sm leading-6 text-orathum-graphite/65">
                      Lo usaremos para personalizar tu lectura.
                    </p>
                  </div>
                  {file && previewUrl ? (
                    <div>
                      <div className="overflow-hidden rounded-xl border border-orathum-stone bg-orathum-ivory">
                        <div className="flex aspect-[4/3] items-center justify-center">
                          <img
                            src={previewUrl}
                            alt="Vista previa de la fotografía de tu mano"
                            className="h-full w-full object-contain"
                          />
                        </div>
                      </div>

                      <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-orathum-graphite/85">{file.name}</p>
                          <p className="mt-0.5 text-xs text-orathum-graphite/55">{formatFileSize(file.size)}</p>
                        </div>
                        <div className="flex flex-wrap items-center gap-2">
                          <label
                            htmlFor="hand-photo"
                            className="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-sm border border-orathum-stone/40 bg-orathum-stone/20 px-4 py-2 text-sm font-medium text-orathum-graphite/85 transition-colors hover:border-orathum-copper/40 hover:text-orathum-graphite focus-within:ring-2 focus-within:ring-orathum-copper-deep focus-within:ring-offset-2 focus-within:ring-offset-orathum-ivory"
                          >
                            <ImagePlus className="h-4 w-4" aria-hidden="true" />
                            Cambiar foto
                            <input
                              id="hand-photo"
                              type="file"
                              accept={ACCEPTED_IMAGE_TYPES.join(',')}
                              className="sr-only"
                              onChange={handleFileInput}
                            />
                          </label>
                          <button
                            type="button"
                            onClick={clearSelection}
                            className="inline-flex min-h-11 items-center gap-1.5 rounded-sm px-3 py-2 text-sm text-orathum-graphite/65 transition-colors hover:bg-orathum-stone/30 hover:text-orathum-graphite focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory"
                          >
                            <X className="h-4 w-4" aria-hidden="true" />
                            Quitar
                          </button>
                        </div>
                      </div>
                    </div>
                  ) : (
                    <>
                      <input
                        id="hand-photo"
                        type="file"
                        accept={ACCEPTED_IMAGE_TYPES.join(',')}
                        capture="environment"
                        className="peer sr-only"
                        onChange={handleFileInput}
                        aria-describedby={validationError ? 'photo-help photo-error' : 'photo-help'}
                        aria-invalid={validationError ? true : undefined}
                      />
                      <label
                        htmlFor="hand-photo"
                        onDragEnter={handleDragEnter}
                        onDragOver={handleDragOver}
                        onDragLeave={handleDragLeave}
                        onDrop={handleDrop}
                        className={`flex min-h-[19rem] cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed px-6 py-10 text-center transition duration-300 peer-focus-visible:ring-2 peer-focus-visible:ring-orathum-copper-deep peer-focus-visible:ring-offset-2 peer-focus-visible:ring-offset-orathum-ivory ${
                          dragActive
                            ? 'border-orathum-copper/70 bg-orathum-copper/5'
                            : 'border-orathum-stone/25 bg-orathum-ivory/25 hover:border-orathum-copper/35 hover:bg-orathum-ivory/40'
                        }`}
                      >
                        <span className="flex h-14 w-14 items-center justify-center rounded-full border border-orathum-mineral/50 bg-orathum-ivory/70 text-orathum-copper-deep">
                          <UploadCloud className="h-6 w-6" strokeWidth={1.5} aria-hidden="true" />
                        </span>
                        <span className="mt-5 text-balance font-display text-2xl font-medium text-orathum-graphite sm:text-[1.7rem]">
                          {dragActive ? 'Suelta la imagen aquí' : 'Arrastra tu foto o elígela desde tu dispositivo'}
                        </span>
                        <span id="photo-help" className="mt-2 max-w-xs text-sm leading-6 text-orathum-graphite/65">
                          Una foto clara de tu palma, con buena luz. JPG, PNG o WEBP, hasta 5 MB.
                        </span>
                        <span className="mt-6 inline-flex items-center gap-2 rounded-sm border border-orathum-stone/40 bg-orathum-stone/20 px-4 py-2 text-xs font-semibold uppercase tracking-[0.16em] text-orathum-graphite/85">
                          <ImagePlus className="h-4 w-4" aria-hidden="true" />
                          Elegir imagen
                        </span>
                      </label>
                    </>
                  )}
                </>
              )}

              {validationError && (
                <p
                  id="photo-error"
                  role="alert"
                  className="mt-4 flex items-start gap-2 rounded-xl border border-orathum-burgundy/60 bg-orathum-burgundy/20 px-4 py-3 text-sm leading-6 text-orathum-graphite"
                >
                  <AlertCircle className="mt-1 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{validationError}</span>
                </p>
              )}

              {submitError && (
                <p
                  role="alert"
                  className="mt-4 flex items-start gap-2 rounded-xl border border-orathum-burgundy/60 bg-orathum-burgundy/20 px-4 py-3 text-sm leading-6 text-orathum-graphite"
                >
                  <AlertCircle className="mt-1 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{submitError}</span>
                </p>
              )}

              <button
                type="submit"
                disabled={isSubmitting}
                className="group mt-6 inline-flex min-h-11 w-full items-center justify-center gap-3 rounded-sm bg-orathum-copper-deep px-6 py-4 text-sm font-semibold tracking-wide text-orathum-ivory shadow-paper transition-colors hover:bg-orathum-plum disabled:cursor-not-allowed disabled:opacity-70 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory"
              >
                <Sparkles className="h-4 w-4" aria-hidden="true" />
                Revelar mi primer mensaje
              </button>

              <p className="mt-4 flex items-center justify-center gap-2 text-center text-xs leading-5 text-orathum-graphite/60">
                <ShieldCheck className="h-4 w-4 shrink-0 text-orathum-copper-deep/60" aria-hidden="true" />
                {isTextExperience
                  ? 'Primero verás una frase gratis. La lectura completa es opcional.'
                  : file
                    ? 'Tu imagen está lista para ser leída.'
                    : 'Primero verás una frase gratis. La lectura completa es opcional.'}
              </p>
            </form>
          </div>
        </motion.section>
      </div>

      <AnimatePresence>
        {isSubmitting && (
          <LoadingRitual
            title="Preparando tu ritual"
            subtitle={
              isTextExperience
                ? 'Estamos guardando tus datos y abriendo el portal hacia tu primera señal.'
                : 'Estamos guardando tu fotografía y abriendo el portal hacia tu primera señal.'
            }
          />
        )}
      </AnimatePresence>
    </motion.main>
  )
}
