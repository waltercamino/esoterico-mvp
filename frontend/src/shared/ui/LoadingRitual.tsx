import { useEffect, useState } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { GuardianPresence } from './GuardianPresence'

const DEFAULT_MESSAGES = ['Analizando...', 'Revelando...', 'Conectando...']

interface LoadingRitualProps {
  title?: string
  subtitle?: string
  messages?: string[]
}

export function LoadingRitual({
  title = 'Preparando tu revelación',
  subtitle = 'No cierres esta ventana: estamos leyendo lo que aún no tiene nombre.',
  messages = DEFAULT_MESSAGES,
}: LoadingRitualProps) {
  const [index, setIndex] = useState(0)
  const shouldReduceMotion = useReducedMotion()

  useEffect(() => {
    if (messages.length <= 1 || shouldReduceMotion) {
      return
    }
    const interval = window.setInterval(() => {
      setIndex((current) => (current + 1) % messages.length)
    }, 2300)
    return () => window.clearInterval(interval)
  }, [messages.length, shouldReduceMotion])

  const activeMessage = shouldReduceMotion ? messages[0] : messages[index % messages.length]

  return (
    <motion.div
      role="status"
      aria-live="polite"
      aria-busy="true"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.3 }}
      className="fixed inset-0 z-50 flex items-center justify-center overflow-hidden bg-orathum-deep px-6"
    >
      <div aria-hidden="true" className="pointer-events-none absolute inset-0">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top,_rgba(24,42,43,0.9),_transparent_58%),radial-gradient(ellipse_at_bottom_right,_rgba(113,63,76,0.28),_transparent_52%),linear-gradient(180deg,#090F13_0%,#101B20_55%,#090F13_100%)]" />
        <div className="absolute left-1/2 top-1/2 h-[34rem] w-[34rem] -translate-x-1/2 -translate-y-1/2 rounded-full bg-orathum-gold/[0.08] blur-[110px]" />
        <div className="bg-star-field absolute inset-0 opacity-40" />
        <div className="bg-grain absolute inset-0 opacity-[0.05] mix-blend-soft-light" />
      </div>

      <div className="relative flex w-full max-w-md flex-col items-center text-center">
        <div className="relative flex h-44 w-44 items-center justify-center sm:h-52 sm:w-52" aria-hidden="true">
          <motion.span
            className="absolute inset-0 rounded-full border border-orathum-gold/15"
            animate={shouldReduceMotion ? undefined : { rotate: 360 }}
            transition={{ duration: 26, repeat: Infinity, ease: 'linear' }}
          >
            <span className="absolute left-1/2 top-0 h-2 w-2 -translate-x-1/2 -translate-y-1/2 rounded-full bg-orathum-gold/90 shadow-[0_0_20px_rgba(185,154,98,0.85)]" />
          </motion.span>
          <motion.span
            className="absolute inset-4 rounded-full border border-dashed border-orathum-gold/20"
            animate={shouldReduceMotion ? undefined : { rotate: -360 }}
            transition={{ duration: 34, repeat: Infinity, ease: 'linear' }}
          />
          <motion.span
            className="absolute inset-10 rounded-full border border-orathum-gold/20 bg-orathum-gold/[0.04]"
            animate={shouldReduceMotion ? undefined : { scale: [1, 1.06, 1], opacity: [0.55, 1, 0.55] }}
            transition={{ duration: 3.2, repeat: Infinity, ease: 'easeInOut' }}
          />
          <div className="relative h-28 w-28 overflow-hidden rounded-[1.75rem] border border-orathum-gold/25 bg-orathum-night/70 shadow-[0_0_40px_-8px_rgba(185,154,98,0.45)] sm:h-32 sm:w-32">
            <GuardianPresence variant="loading" className="h-full w-full object-cover" />
          </div>
        </div>

        <p className="mt-8 text-balance font-display text-4xl font-medium leading-tight text-orathum-ivory sm:text-5xl">
          {title}
        </p>

        <div className="mt-4 flex h-10 items-center justify-center" aria-hidden="true">
          <AnimatePresence mode="wait" initial={false}>
            <motion.p
              key={activeMessage}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.35, ease: 'easeOut' }}
              className="font-display text-2xl italic text-orathum-gold/95 sm:text-3xl"
            >
              {activeMessage}
            </motion.p>
          </AnimatePresence>
        </div>

        <p className="mt-3 max-w-sm text-sm leading-6 text-orathum-ivory/65">{subtitle}</p>
        <p className="sr-only">
          {title}. {subtitle}
        </p>

        <div className="mt-8 h-px w-56 overflow-hidden rounded-full bg-white/10" aria-hidden="true">
          <motion.span
            className="block h-full w-1/2 bg-gradient-to-r from-transparent via-orathum-gold/80 to-transparent"
            animate={shouldReduceMotion ? undefined : { x: ['-100%', '200%'] }}
            transition={{ duration: 1.8, repeat: Infinity, ease: 'easeInOut' }}
          />
        </div>
      </div>
    </motion.div>
  )
}
