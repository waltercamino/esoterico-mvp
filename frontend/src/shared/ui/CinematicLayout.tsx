import type { ReactNode } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { LogOut, UserRound } from 'lucide-react'
import { Link } from 'react-router-dom'
import { AudioToggleButton } from './AudioController'
import { AuthModal } from './AuthModal'
import { useAuth } from './AuthController'

interface CinematicLayoutProps {
  children: ReactNode
}

function AuthControl() {
  const { user, isLoading, openAuthModal, logout } = useAuth()

  if (isLoading) {
    return (
      <span
        aria-hidden="true"
        className="h-9 w-24 animate-pulse rounded-full border border-white/5 bg-white/5"
      />
    )
  }

  if (user) {
    return (
      <div className="flex items-center gap-2">
        <span
          className="hidden max-w-[9rem] truncate text-xs font-medium text-orathum-ivory/75 sm:inline"
          title={user.email ?? undefined}
        >
          {user.name || user.email || 'Tu cuenta'}
        </span>
        <button
          type="button"
          onClick={() => void logout()}
          className="inline-flex h-9 items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.04] px-3.5 text-xs font-medium text-orathum-ivory/75 transition-colors hover:border-orathum-gold/30 hover:text-orathum-ivory focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-gold/70 focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-deep"
        >
          <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
          Salir
        </button>
      </div>
    )
  }

  return (
    <button
      type="button"
      onClick={openAuthModal}
      className="inline-flex h-9 items-center gap-2 rounded-full border border-orathum-gold/25 bg-orathum-gold/[0.07] px-4 text-xs font-semibold uppercase tracking-[0.14em] text-orathum-ivory transition duration-300 hover:border-orathum-gold/45 hover:bg-orathum-gold/10 hover:shadow-glow-gold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-gold/70 focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-deep"
    >
      <UserRound className="h-3.5 w-3.5" aria-hidden="true" />
      Ingresar
    </button>
  )
}

export function CinematicLayout({ children }: CinematicLayoutProps) {
  const shouldReduceMotion = useReducedMotion()

  return (
    <div className="relative min-h-screen overflow-x-hidden bg-orathum-deep text-orathum-ivory">
      <div aria-hidden="true" className="pointer-events-none fixed inset-0 z-0 overflow-hidden">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top,_rgba(185,154,98,0.18),_transparent_55%),radial-gradient(ellipse_at_bottom_right,_rgba(113,63,76,0.16),_transparent_50%),linear-gradient(180deg,#090F13_0%,#101B20_52%,#090F13_100%)]" />
        <div className="bg-star-field absolute inset-0 opacity-40" />
        <motion.div
          className="absolute -left-40 top-[-12%] h-[34rem] w-[34rem] rounded-full bg-orathum-gold/[0.08] blur-[130px]"
          animate={shouldReduceMotion ? undefined : { x: [0, 70, 0], y: [0, 45, 0], scale: [1, 1.15, 1] }}
          transition={{ duration: 20, repeat: Infinity, ease: 'easeInOut' }}
        />
        <motion.div
          className="absolute -right-32 top-[24%] h-[30rem] w-[30rem] rounded-full bg-orathum-gold/10 blur-[120px]"
          animate={shouldReduceMotion ? undefined : { x: [0, -55, 0], y: [0, 60, 0], scale: [1, 1.18, 1] }}
          transition={{ duration: 24, repeat: Infinity, ease: 'easeInOut', delay: 2 }}
        />
        <motion.div
          className="absolute bottom-[-18%] left-[28%] h-[26rem] w-[26rem] rounded-full bg-orathum-gold/[0.06] blur-[120px]"
          animate={shouldReduceMotion ? undefined : { x: [0, 40, 0], y: [0, -40, 0], scale: [1, 1.1, 1] }}
          transition={{ duration: 22, repeat: Infinity, ease: 'easeInOut', delay: 4 }}
        />
        <div className="bg-grain absolute inset-0 opacity-[0.04] mix-blend-overlay" />
        <div className="absolute inset-0 bg-orathum-deep/50" />
        <div className="absolute inset-x-0 bottom-0 h-48 bg-gradient-to-t from-orathum-deep to-transparent" />
      </div>

      <header className="relative z-20 mx-auto flex w-full max-w-6xl items-center justify-between px-5 py-6 sm:px-8">
        <Link
          to="/"
          aria-label="ORATHUM, volver al inicio"
          className="group inline-flex items-center gap-3 rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-gold/70 focus-visible:ring-offset-4 focus-visible:ring-offset-orathum-deep"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-full border border-orathum-gold/25 bg-orathum-gold/[0.07] transition-colors duration-300 group-hover:border-orathum-gold/45 group-hover:bg-orathum-gold/10">
            <img src="/orathum-mark.svg" alt="" className="h-4 w-4" aria-hidden="true" />
          </span>
          <span className="font-display text-[1.65rem] font-medium leading-none tracking-[0.12em] text-orathum-ivory">
            ORATHUM
          </span>
        </Link>
        <div className="flex items-center gap-2.5 sm:gap-3">
          <span className="hidden items-center gap-2 text-[0.68rem] font-medium uppercase tracking-[0.28em] text-orathum-ivory/50 lg:flex">
            <span className="h-1 w-1 rounded-full bg-orathum-gold/80" aria-hidden="true" />
            Cada señal guarda una historia
          </span>
          <AuthControl />
          <AudioToggleButton />
        </div>
      </header>

      <div className="relative z-10">{children}</div>

      <footer className="relative z-10 mx-auto flex w-full max-w-6xl flex-col items-center justify-between gap-3 px-5 py-8 text-center text-xs text-orathum-ivory/45 sm:flex-row sm:px-8 sm:text-left">
        <p>ORATHUM · Cada señal guarda una historia.</p>
        <p className="text-orathum-ivory/30">Lecturas simbólicas, no diagnósticos ni certezas absolutas.</p>
      </footer>

      <AuthModal />
    </div>
  )
}
