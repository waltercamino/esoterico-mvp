import { motion } from 'framer-motion'
import { ArrowRight, Fingerprint, LockKeyhole, ShieldCheck, Sparkles, UploadCloud, Volume2, VolumeX, WandSparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import { fadeUp, pageVariants, staggerContainer } from '../../shared/lib/motion'
import { usePageTitle } from '../../shared/lib/usePageTitle'
import { useAudio } from '../../shared/ui/AudioController'
import { BackgroundVideo } from '../../shared/ui/BackgroundVideo'

const steps = [
  {
    icon: UploadCloud,
    title: 'Comparte una fotografía',
    description: 'Una imagen clara de tu palma, con luz natural y sin filtros, es suficiente para comenzar.',
  },
  {
    icon: WandSparkles,
    title: 'Recibe tu primera señal',
    description: 'Leemos los trazos de tu mano y te devolvemos una frase breve, gratuita, para saber si resuena contigo.',
  },
  {
    icon: LockKeyhole,
    title: 'Desbloquea tu lectura',
    description: 'Con un único pago accedes al mensaje completo: tu frase de impacto, el desarrollo y un consejo simbólico.',
  },
]

export function HomePage() {
  usePageTitle('Lecturas que te nombran')
  const { soundOn, enableSound } = useAudio()

  const handleStart = () => {
    enableSound()
  }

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
      <section className="grid items-center gap-14 lg:grid-cols-[1.08fr_0.92fr] lg:gap-12">
        <motion.div
          variants={staggerContainer}
          initial="hidden"
          animate="visible"
          className="max-w-2xl"
        >
          <motion.p
            variants={fadeUp}
            className="inline-flex items-center gap-2 rounded-full border border-amber-100/10 bg-amber-100/[0.04] px-3.5 py-1.5 text-[0.68rem] font-semibold uppercase tracking-[0.26em] text-amber-100/80"
          >
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            Un ritual para este momento
          </motion.p>

          <motion.h1
            variants={fadeUp}
            className="text-shadow-soft mt-6 text-balance font-display text-[3.4rem] font-medium leading-[0.92] tracking-[-0.02em] text-stone-50 sm:text-7xl lg:text-[5.2rem]"
          >
            Lo que buscas
            <br />
            <span className="italic text-mystic-light/90">ya está en tus manos.</span>
          </motion.h1>

          <motion.p
            variants={fadeUp}
            className="text-shadow-soft mt-7 max-w-xl text-pretty text-base leading-8 text-stone-200 sm:text-lg"
          >
            Una pausa para mirar lo que suele pasar desapercibido. Sube una fotografía de tu mano y recibe una
            lectura simbólica creada para este instante de tu historia.
          </motion.p>

          <motion.div variants={fadeUp} className="mt-9 flex flex-col gap-4 sm:flex-row sm:items-center">
            <Link
              to="/experiencia/lectura-de-manos"
              onClick={handleStart}
              className="group inline-flex items-center justify-center gap-3 rounded-full bg-amber-100 px-7 py-4 text-sm font-semibold tracking-wide text-gray-950 shadow-[0_0_45px_-12px_rgba(253,230,138,0.65)] transition duration-300 hover:bg-amber-50 hover:shadow-[0_0_55px_-10px_rgba(253,230,138,0.8)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-100 focus-visible:ring-offset-4 focus-visible:ring-offset-gray-950"
            >
              {soundOn ? (
                <Volume2 className="h-4 w-4" aria-hidden="true" />
              ) : (
                <VolumeX className="h-4 w-4 opacity-70" aria-hidden="true" />
              )}
              Comenzar mi lectura
              <ArrowRight
                className="h-4 w-4 transition-transform duration-300 group-hover:translate-x-1"
                aria-hidden="true"
              />
            </Link>
            <p className="flex items-center gap-2.5 text-sm text-stone-400">
              <ShieldCheck className="h-4 w-4 shrink-0 text-amber-100/70" aria-hidden="true" />
              Tu primera revelación es gratuita
            </p>
          </motion.div>

          <motion.ul
            variants={fadeUp}
            className="mt-9 flex flex-wrap gap-x-8 gap-y-3 text-sm text-stone-400"
            aria-label="Detalles de la experiencia"
          >
            <li className="flex items-center gap-2">
              <span className="h-1 w-1 rounded-full bg-amber-200/70" aria-hidden="true" />
              Solo necesitas una foto de tu palma
            </li>
            <li className="flex items-center gap-2">
              <span className="h-1 w-1 rounded-full bg-amber-200/70" aria-hidden="true" />
              Primera señal sin costo
            </li>
            <li className="flex items-center gap-2">
              <span className="h-1 w-1 rounded-full bg-amber-200/70" aria-hidden="true" />
              Pago único para la lectura completa
            </li>
          </motion.ul>
        </motion.div>

        <motion.div
          variants={fadeUp}
          initial="hidden"
          animate="visible"
          transition={{ delay: 0.15 }}
          className="relative mx-auto w-full max-w-md lg:justify-self-end"
        >
          <div
            aria-hidden="true"
            className="absolute -inset-8 rounded-[3rem] bg-[radial-gradient(circle_at_50%_35%,rgba(253,230,138,0.18),transparent_60%)] blur-2xl"
          />
          <div className="relative overflow-hidden rounded-[2.25rem] border border-white/5 bg-gradient-to-b from-white/[0.06] via-white/[0.03] to-transparent p-7 shadow-[0_30px_80px_-30px_rgba(0,0,0,0.9)] backdrop-blur-xl sm:p-9">
            <div className="flex items-center justify-between gap-4">
              <p className="text-[0.65rem] font-semibold uppercase tracking-[0.32em] text-amber-100/65">
                Lectura de manos
              </p>
              <span className="rounded-full border border-white/5 bg-white/5 px-3 py-1 text-[0.65rem] uppercase tracking-[0.2em] text-stone-400">
                Simbólica
              </span>
            </div>

            <div className="relative mt-8 flex items-center justify-center py-4" aria-hidden="true">
              <div className="absolute h-48 w-48 rounded-full border border-amber-100/10" />
              <div className="absolute h-64 w-64 rounded-full border border-dashed border-amber-100/[0.08]" />
              <div className="animate-soft-pulse absolute h-44 w-44 rounded-full bg-amber-200/10 blur-3xl" />
              <div className="relative flex h-36 w-36 items-center justify-center rounded-full bg-[radial-gradient(circle_at_40%_30%,rgba(253,230,138,0.22),rgba(10,10,15,0.4)_70%)] shadow-[0_0_60px_-12px_rgba(253,230,138,0.35)]">
                <Fingerprint className="h-20 w-20 text-amber-100/90" strokeWidth={0.9} />
              </div>
            </div>

            <blockquote className="mt-6 text-center">
              <p className="text-balance font-display text-2xl italic leading-snug text-stone-100 sm:text-[1.7rem]">
                “Las líneas de tu mano guardan la memoria de lo que aún estás por decidir.”
              </p>
            </blockquote>

            <div className="mt-7 flex items-center justify-center gap-2 border-t border-white/5 pt-5 text-xs text-stone-500">
              <Sparkles className="h-3.5 w-3.5 text-amber-100/70" aria-hidden="true" />
              Una lectura para mirarte de otra manera
            </div>
          </div>
        </motion.div>
      </section>

      <section aria-labelledby="steps-title" className="mt-20 sm:mt-24">
        <motion.div
          variants={staggerContainer}
          initial="hidden"
          animate="visible"
          className="mb-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between"
        >
          <motion.div variants={fadeUp}>
            <p className="text-[0.68rem] font-semibold uppercase tracking-[0.28em] text-amber-100/65">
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
                className="relative bg-mystic-800/80 p-7 backdrop-blur-xl sm:p-8"
              >
                <div className="flex items-center justify-between gap-4">
                  <span className="font-display text-4xl italic text-amber-100/40" aria-hidden="true">
                    0{index + 1}
                  </span>
                  <span className="flex h-10 w-10 items-center justify-center rounded-full border border-amber-100/10 bg-amber-100/[0.05] text-amber-100/85">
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
