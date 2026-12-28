import type { ReactNode } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { LogOut, Sparkles, UserRound } from 'lucide-react'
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
          className="hidden max-w-[9rem] truncate text-xs font-medium text-stone-300 sm:inline"
          title={user.email ?? undefined}
        >
          {user.name || user.email || 'Tu cuenta'}
        </span>
        <button
          type="button"
          onClick={() => void logout()}
          className="inline-flex h-9 items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.04] px-3.5 text-xs font-medium text-stone-300 transition-colors hover:border-mystic-gold/30 hover:text-mystic-light focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-mystic-gold/70 focus-visible:ring-offset-2 focus-visible:ring-offset-mystic-950"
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
      className="inline-flex h-9 items-center gap-2 rounded-full border border-mystic-gold/25 bg-mystic-gold/[0.07] px-4 text-xs font-semibold uppercase tracking-[0.14em] text-mystic-light transition duration-300 hover:border-mystic-gold/45 hover:bg-mystic-gold/10 hover:shadow-glow-gold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-mystic-gold/70 focus-visible:ring-offset-2 focus-visible:ring-offset-mystic-950"
    >
      <UserRound className="h-3.5 w-3.5" aria-hidden="true" />
      Ingresar
    </button>
  )
}

export function CinematicLayout({ children }: CinematicLayoutProps) {
  const shouldReduceMotion = useReducedMotion()

  return (
    <div className="relative min-h-screen overflow-x-hidden bg-mystic-950 text-stone-100">
      <div aria-hidden="true" className="pointer-events-none fixed inset-0 z-0 overflow-hidden">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top,_rgba(212,175,55,0.16),_transparent_55%),radial-gradient(ellipse_at_bottom_right,_rgba(212,175,55,0.1),_transparent_50%),linear-gradient(180deg,#020203_0%,#0a0806_50%,#020203_100%)]" />
        <div className="bg-star-field absolute inset-0 opacity-40" />
        <motion.div
          className="absolute -left-40 top-[-12%] h-[34rem] w-[34rem] rounded-full bg-mystic-gold/[0.08] blur-[130px]"
          animate={shouldReduceMotion ? undefined : { x: [0, 70, 0], y: [0, 45, 0], scale: [1, 1.15, 1] }}
          transition={{ duration: 20, repeat: Infinity, ease: 'easeInOut' }}
        />
        <motion.div
          className="absolute -right-32 top-[24%] h-[30rem] w-[30rem] rounded-full bg-mystic-gold/10 blur-[120px]"
          animate={shouldReduceMotion ? undefined : { x: [0, -55, 0], y: [0, 60, 0], scale: [1, 1.18, 1] }}
          transition={{ duration: 24, repeat: Infinity, ease: 'easeInOut', delay: 2 }}
        />
        <motion.div
          className="absolute bottom-[-18%] left-[28%] h-[26rem] w-[26rem] rounded-full bg-mystic-gold/[0.06] blur-[120px]"
          animate={shouldReduceMotion ? undefined : { x: [0, 40, 0], y: [0, -40, 0], scale: [1, 1.1, 1] }}
          transition={{ duration: 22, repeat: Infinity, ease: 'easeInOut', delay: 4 }}
        />
        <div className="bg-grain absolute inset-0 opacity-[0.04] mix-blend-overlay" />
        <div className="absolute inset-0 bg-mystic-950/50" />
        <div className="absolute inset-x-0 bottom-0 h-48 bg-gradient-to-t from-mystic-950 to-transparent" />
      </div>

      <header className="relative z-20 mx-auto flex w-full max-w-6xl items-center justify-between px-5 py-6 sm:px-8">
        <Link
          to="/"
          aria-label="Esotérico, volver al inicio"
          className="group inline-flex items-center gap-3 rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-mystic-gold/70 focus-visible:ring-offset-4 focus-visible:ring-offset-mystic-950"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-full border border-mystic-gold/25 bg-mystic-gold/[0.07] text-mystic-light transition-colors duration-300 group-hover:border-mystic-gold/45 group-hover:bg-mystic-gold/10">
            <Sparkles className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
          </span>
          <span className="font-display text-[1.65rem] font-medium leading-none tracking-wide text-mystic-light">
            Esotérico
          </span>
        </Link>
        <div className="flex items-center gap-2.5 sm:gap-3">
          <span className="hidden items-center gap-2 text-[0.68rem] font-medium uppercase tracking-[0.28em] text-mystic-light/45 lg:flex">
            <span className="h-1 w-1 rounded-full bg-mystic-gold/80" aria-hidden="true" />
            Lecturas que te nombran
          </span>
          <AuthControl />
          <AudioToggleButton />
        </div>
      </header>

      <div className="relative z-10">{children}</div>

      <footer className="relative z-10 mx-auto flex w-full max-w-6xl flex-col items-center justify-between gap-3 px-5 py-8 text-center text-xs text-mystic-light/45 sm:flex-row sm:px-8 sm:text-left">
        <p>Esotérico · Un espacio para leer lo que aún no tiene nombre.</p>
        <p className="text-mystic-light/30">Lecturas simbólicas, no diagnósticos ni certezas absolutas.</p>
      </footer>

      <AuthModal />
    </div>
  )
}
