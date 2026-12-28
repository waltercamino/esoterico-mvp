import { useCallback, useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import {
  AlertCircle,
  LockKeyhole,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  Volume2,
  VolumeX,
  WandSparkles,
} from 'lucide-react'
import { apiRequest } from '../../shared/lib/api'
import { getErrorMessage } from '../../shared/lib/errors'
import { fadeUp, pageVariants, staggerContainer } from '../../shared/lib/motion'
import { usePageTitle } from '../../shared/lib/usePageTitle'
import { useAudio } from '../../shared/ui/AudioController'
import { BackgroundVideo } from '../../shared/ui/BackgroundVideo'
import type { Experience } from '../../shared/types/api'
import { ExperienceCard } from './ExperienceCard'

const steps = [
  {
    icon: UploadCloud,
    title: 'Elige tu experiencia',
    description: 'Explora el catálogo y entra en el ritual que resuene con este momento de tu historia.',
  },
  {
    icon: WandSparkles,
    title: 'Recibe tu primera señal',
    description: 'Comparte una foto o tus datos según la experiencia y recibe una frase breve, gratuita, para saber si resuena contigo.',
  },
  {
    icon: LockKeyhole,
    title: 'Desbloquea tu lectura completa',
    description: 'Con un pago único accedes a tu frase de impacto, el desarrollo y un consejo simbólico.',
  },
]

type CatalogState = 'loading' | 'ready' | 'error'

export function HomePage() {
  usePageTitle('Catálogo de experiencias')
  const { soundOn, enableSound } = useAudio()

  const [experiences, setExperiences] = useState<Experience[]>([])
  const [catalogState, setCatalogState] = useState<CatalogState>('loading')
  const [catalogError, setCatalogError] = useState('')
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let active = true
    setCatalogState('loading')
    setCatalogError('')

    apiRequest<Experience[]>('/experiences/')
      .then((data) => {
        if (!active) {
          return
        }
        setExperiences(data)
        setCatalogState('ready')
      })
      .catch((error: unknown) => {
        if (!active) {
          return
        }
        setCatalogError(getErrorMessage(error, 'No pudimos abrir el catálogo. Inténtalo nuevamente.'))
        setCatalogState('error')
      })

    return () => {
      active = false
    }
  }, [reloadKey])

  const handleStart = useCallback(() => {
    enableSound()
    const catalog = document.getElementById('experiencias')
    if (!catalog) {
      return
    }
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    catalog.scrollIntoView({ behavior: prefersReducedMotion ? 'auto' : 'smooth', block: 'start' })
  }, [enableSound])

  return (
    <>
      <BackgroundVideo src="/welcome-ritual.mp4" />
      <motion.main
        variants={pageVariants}
        initial="initial"
        animate="animate"
        exit="exit"
        className="relative z-10 mx-auto w-full max-w-6xl px-5 pb-16 pt-4 sm:px-8 sm:pt-8"
      >
        <section className="max-w-3xl">
          <motion.div variants={staggerContainer} initial="hidden" animate="visible">
            <motion.p
              variants={fadeUp}
              className="inline-flex items-center gap-2 rounded-full border border-mystic-gold/20 bg-mystic-gold/[0.06] px-3.5 py-1.5 text-[0.68rem] font-semibold uppercase tracking-[0.26em] text-mystic-light/85"
            >
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Catálogo de experiencias
            </motion.p>

            <motion.h1
              variants={fadeUp}
              className="text-shadow-soft mt-6 text-balance font-display text-[3.2rem] font-medium leading-[0.94] tracking-[-0.02em] text-stone-50 sm:text-7xl lg:text-[5rem]"
            >
              Lo que buscas tiene
              <br />
              <span className="italic text-mystic-light/90">más de una forma.</span>
            </motion.h1>

            <motion.p
              variants={fadeUp}
              className="text-shadow-soft mt-7 max-w-2xl text-pretty text-base leading-8 text-stone-200 sm:text-lg"
            >
              Lectura de manos, numerología y nuevas experiencias simbólicas. Elige el lenguaje que te llame hoy,
              recibe una primera señal gratis y profundiza solo si resuena contigo.
            </motion.p>

            <motion.div variants={fadeUp} className="mt-9 flex flex-col gap-4 sm:flex-row sm:items-center">
              <button
                type="button"
                onClick={handleStart}
                aria-label={
                  soundOn
                    ? 'Comenzar mi lectura, sonido ambiental activado'
                    : 'Comenzar mi lectura y activar el sonido ambiental'
                }
                className="group inline-flex items-center justify-center gap-3 rounded-full bg-mystic-light px-7 py-4 text-sm font-semibold tracking-wide text-mystic-950 shadow-glow-gold transition duration-300 hover:bg-white hover:shadow-glow-gold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-mystic-light focus-visible:ring-offset-4 focus-visible:ring-offset-mystic-950"
              >
                {soundOn ? (
                  <Volume2 className="h-4 w-4 text-mystic-950" aria-hidden="true" />
                ) : (
                  <VolumeX className="h-4 w-4 text-mystic-950/70" aria-hidden="true" />
                )}
                Comenzar mi lectura
              </button>
              <p className="flex items-center gap-2.5 text-sm text-stone-400">
                <ShieldCheck className="h-4 w-4 shrink-0 text-mystic-light/70" aria-hidden="true" />
                Tu primera revelación es gratuita
              </p>
            </motion.div>

            <motion.ul
              variants={fadeUp}
              className="mt-9 flex flex-wrap gap-x-8 gap-y-3 text-sm text-stone-400"
              aria-label="Detalles de las experiencias"
            >
              <li className="flex items-center gap-2">
                <span className="h-1 w-1 rounded-full bg-mystic-gold/80" aria-hidden="true" />
                Distintos lenguajes simbólicos
              </li>
              <li className="flex items-center gap-2">
                <span className="h-1 w-1 rounded-full bg-mystic-gold/80" aria-hidden="true" />
                Primera señal sin costo ni registro
              </li>
              <li className="flex items-center gap-2">
                <span className="h-1 w-1 rounded-full bg-mystic-gold/80" aria-hidden="true" />
                Pago único para la lectura completa
              </li>
            </motion.ul>
          </motion.div>
        </section>

        <section id="experiencias" aria-labelledby="catalog-title" className="mt-20 scroll-mt-8 sm:mt-24">
          <motion.div
            variants={staggerContainer}
            initial="hidden"
            animate="visible"
            className="mb-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between"
          >
            <motion.div variants={fadeUp}>
              <p className="text-[0.68rem] font-semibold uppercase tracking-[0.28em] text-mystic-light/65">
                Experiencias disponibles
              </p>
              <h2 id="catalog-title" className="mt-2 font-display text-3xl font-medium text-stone-50 sm:text-4xl">
                Un catálogo para cada pregunta.
              </h2>
            </motion.div>
            <motion.p variants={fadeUp} className="max-w-sm text-sm leading-6 text-stone-400">
              Cada experiencia tiene su propio lenguaje. Elige la que te llame ahora y recibe tu primera señal.
            </motion.p>
          </motion.div>

          {catalogState === 'loading' && (
            <div aria-busy="true">
              <p role="status" className="sr-only">
                Cargando experiencias...
              </p>
              <div aria-hidden="true" className="grid gap-6 md:grid-cols-2">
                {[0, 1].map((item) => (
                  <div
                    key={item}
                    className="animate-pulse rounded-[2rem] border border-white/5 bg-white/[0.03] p-7 sm:p-8"
                  >
                    <div className="h-14 w-14 rounded-2xl bg-white/10" />
                    <div className="mt-8 h-3 w-24 rounded-full bg-white/10" />
                    <div className="mt-4 h-8 w-3/5 rounded-2xl bg-white/10" />
                    <div className="mt-4 h-4 w-full rounded-full bg-white/5" />
                    <div className="mt-3 h-4 w-4/5 rounded-full bg-white/5" />
                    <div className="mt-10 flex items-end justify-between gap-4">
                      <div className="h-10 w-28 rounded-xl bg-white/5" />
                      <div className="h-10 w-28 rounded-full bg-white/10" />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {catalogState === 'error' && (
            <div
              role="alert"
              className="flex flex-col items-center justify-center rounded-[2rem] border border-white/5 bg-mystic-950/60 px-6 py-14 text-center backdrop-blur-xl"
            >
              <span className="flex h-12 w-12 items-center justify-center rounded-full border border-mystic-gold/20 bg-mystic-gold/[0.06] text-mystic-light/80">
                <AlertCircle className="h-5 w-5" strokeWidth={1.5} aria-hidden="true" />
              </span>
              <p className="mt-5 font-display text-2xl font-medium text-stone-50">
                No pudimos abrir el catálogo.
              </p>
              <p className="mt-2 max-w-md text-sm leading-7 text-stone-400">{catalogError}</p>
              <button
                type="button"
                onClick={() => setReloadKey((value) => value + 1)}
                className="mt-6 inline-flex items-center gap-2 rounded-full bg-mystic-light px-5 py-3 text-sm font-semibold text-mystic-950 transition duration-300 hover:bg-white hover:shadow-glow-gold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-mystic-light focus-visible:ring-offset-4 focus-visible:ring-offset-mystic-950"
              >
                <RotateCcw className="h-4 w-4" aria-hidden="true" />
                Intentar nuevamente
              </button>
            </div>
          )}

          {catalogState === 'ready' && experiences.length === 0 && (
            <div className="rounded-[2rem] border border-white/5 bg-mystic-950/60 px-6 py-14 text-center backdrop-blur-xl">
              <p className="font-display text-2xl font-medium text-stone-50">
                Las experiencias están tomando un respiro.
              </p>
              <p className="mx-auto mt-2 max-w-md text-sm leading-7 text-stone-400">
                Vuelve en unos instantes para descubrir los rituales disponibles.
              </p>
            </div>
          )}

          {catalogState === 'ready' && experiences.length > 0 && (
            <motion.div
              variants={staggerContainer}
              initial="hidden"
              animate="visible"
              className="grid gap-6 md:grid-cols-2"
            >
              {experiences.map((experience, index) => (
                <ExperienceCard key={experience.id} experience={experience} index={index} />
              ))}
            </motion.div>
          )}
        </section>

        <section aria-labelledby="steps-title" className="mt-20 sm:mt-24">
          <motion.div
            variants={staggerContainer}
            initial="hidden"
            animate="visible"
            className="mb-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between"
          >
            <motion.div variants={fadeUp}>
              <p className="text-[0.68rem] font-semibold uppercase tracking-[0.28em] text-mystic-light/65">
                Cómo funciona
              </p>
              <h2 id="steps-title" className="mt-2 font-display text-3xl font-medium text-stone-50 sm:text-4xl">
                Tres pasos, una nueva lectura.
              </h2>
            </motion.div>
            <motion.p variants={fadeUp} className="max-w-sm text-sm leading-6 text-stone-400">
              Sin suscripciones ni promesas absolutas. Solo una interpretación simbólica para acompañarte.
            </motion.p>
          </motion.div>

          <motion.div
            variants={staggerContainer}
            initial="hidden"
            animate="visible"
            className="shadow-glow-gold grid gap-px overflow-hidden rounded-[2rem] border border-white/5 bg-white/5 sm:grid-cols-3"
          >
            {steps.map((step, index) => {
              const Icon = step.icon
              return (
                <motion.article
                  key={step.title}
                  variants={fadeUp}
                  className="relative bg-mystic-900/80 p-7 backdrop-blur-xl sm:p-8"
                >
                  <div className="flex items-center justify-between gap-4">
                    <span className="font-display text-4xl italic text-mystic-light/40" aria-hidden="true">
                      0{index + 1}
                    </span>
                    <span className="flex h-10 w-10 items-center justify-center rounded-full border border-mystic-gold/20 bg-mystic-gold/[0.06] text-mystic-light/85">
                      <Icon className="h-4 w-4" strokeWidth={1.6} aria-hidden="true" />
                    </span>
                  </div>
                  <h3 className="mt-8 text-base font-semibold text-stone-100">{step.title}</h3>
                  <p className="mt-2 text-sm leading-6 text-stone-400">{step.description}</p>
                </motion.article>
              )
            })}
          </motion.div>
        </section>
      </motion.main>
    </>
  )
}
