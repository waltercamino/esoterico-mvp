import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { AudioToggleButton } from './AudioController'
import { AuthModal } from './AuthModal'
import { useAuth } from './AuthController'
import { LogOut, UserRound } from 'lucide-react'

interface CinematicLayoutProps {
  children: ReactNode
}

function AuthControl() {
  const { user, isLoading, openAuthModal, logout } = useAuth()

  if (isLoading) {
    return (
      <span
        aria-hidden="true"
        className="h-11 w-11 animate-pulse rounded-sm border border-orathum-stone/40 bg-orathum-stone/20 sm:w-24"
      />
    )
  }

  if (user) {
    return (
      <div className="flex items-center gap-2">
        <span
          className="hidden max-w-[9rem] truncate text-xs font-medium text-orathum-graphite/70 sm:inline"
          title={user.email ?? undefined}
        >
          {user.name || user.email || 'Tu cuenta'}
        </span>
        <button
          type="button"
          onClick={() => void logout()}
          className="inline-flex h-11 items-center gap-1.5 rounded-sm border border-orathum-stone/40 bg-orathum-ivory/80 px-3.5 text-xs font-medium text-orathum-graphite/70 transition-colors hover:border-orathum-copper hover:text-orathum-copper-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory"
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
      aria-label="Ingresar"
      className="inline-flex h-11 w-11 items-center justify-center gap-2 rounded-sm border border-orathum-copper bg-transparent px-3 text-xs font-semibold uppercase tracking-[0.14em] text-orathum-copper-deep transition-colors duration-300 hover:bg-orathum-copper/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:w-auto sm:px-4"
    >
      <UserRound className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span className="hidden sm:inline">Ingresar</span>
    </button>
  )
}

export function CinematicLayout({ children }: CinematicLayoutProps) {
  return (
    <div className="relative min-h-screen overflow-x-hidden bg-orathum-ivory text-orathum-graphite">
      <header className="relative z-20 mx-auto flex w-full max-w-6xl items-center justify-between px-5 py-4 border-b border-orathum-stone/40 bg-orathum-ivory/95 sm:px-8">
        <Link
          to="/"
          aria-label="ORATHUM, volver al inicio"
          className="group inline-flex min-h-11 shrink-0 items-center gap-2 rounded-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:gap-3"
        >
          <img src="/orathum-mark.svg" alt="" className="h-6 w-6 sm:h-7 sm:w-7" aria-hidden="true" />
          <span className="font-display text-[1.45rem] font-medium leading-none tracking-[0.1em] text-orathum-graphite sm:text-[1.65rem] sm:tracking-[0.12em]">
            ORATHUM
          </span>
        </Link>
        <div className="flex items-center gap-2.5 sm:gap-3">
          <span className="hidden items-center gap-2 text-[0.68rem] font-medium uppercase tracking-[0.28em] text-orathum-graphite/60 lg:flex">
            <span className="h-1 w-1 rounded-full bg-orathum-copper/80" aria-hidden="true" />
            Cada señal guarda una historia
          </span>
          <AuthControl />
          <AudioToggleButton />
        </div>
      </header>

      <div className="relative z-10">{children}</div>

      <footer className="relative z-10 mx-auto flex w-full max-w-6xl flex-col items-center justify-between gap-3 px-5 py-8 text-center text-xs text-orathum-graphite/50 sm:flex-row sm:px-8 sm:text-left">
        <p>ORATHUM · Cada señal guarda una historia.</p>
        <p className="text-orathum-graphite/40">Lecturas simbólicas, no diagnósticos ni certezas absolutas.</p>
      </footer>

      <AuthModal />
    </div>
  )
}
