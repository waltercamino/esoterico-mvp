import { useEffect, useRef } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ShieldCheck, Sparkles, X } from 'lucide-react'
import { useAuth } from './AuthController'

const FOCUSABLE_SELECTOR =
  'a[href], button:not([disabled]), textarea, input, select, [tabindex]:not([tabindex="-1"])'

export function AuthModal() {
  const { isAuthModalOpen, closeAuthModal, loginWithProvider } = useAuth()
  const dialogRef = useRef<HTMLDivElement>(null)
  const previouslyFocusedRef = useRef<HTMLElement | null>(null)

  useEffect(() => {
    if (!isAuthModalOpen) {
      return
    }

    previouslyFocusedRef.current = document.activeElement as HTMLElement | null
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'

    const focusTimer = window.setTimeout(() => {
      const dialog = dialogRef.current
      if (!dialog) {
        return
      }
      const focusable = dialog.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR)
      ;(focusable[0] ?? dialog).focus()
    }, 30)

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault()
        closeAuthModal()
        return
      }
      if (event.key !== 'Tab') {
        return
      }
      const dialog = dialogRef.current
      if (!dialog) {
        return
      }
      const focusable = Array.from(dialog.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR)).filter(
        (element) => element.offsetParent !== null
      )
      if (focusable.length === 0) {
        event.preventDefault()
        return
      }
      const first = focusable[0]
      const last = focusable[focusable.length - 1]
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    return () => {
      window.clearTimeout(focusTimer)
      document.removeEventListener('keydown', handleKeyDown)
      document.body.style.overflow = previousOverflow
      previouslyFocusedRef.current?.focus?.()
    }
  }, [isAuthModalOpen, closeAuthModal])

  return (
    <AnimatePresence>
      {isAuthModalOpen && (
        <motion.div
          className="fixed inset-0 z-50 flex items-center justify-center px-4 py-8"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
        >
          <button
            type="button"
            aria-label="Cerrar inicio de sesión"
            tabIndex={-1}
            onClick={closeAuthModal}
            className="absolute inset-0 h-full w-full cursor-default bg-black/75 backdrop-blur-sm"
          />
          <motion.div
            ref={dialogRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby="auth-modal-title"
            aria-describedby="auth-modal-description"
            tabIndex={-1}
            initial={{ opacity: 0, y: 18, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 12, scale: 0.98 }}
            transition={{ duration: 0.25, ease: 'easeOut' }}
            className="relative w-full max-w-md overflow-hidden rounded-[2rem] border border-orathum-gold/15 bg-orathum-deep/95 p-6 text-left shadow-[0_35px_100px_-30px_rgba(0,0,0,1)] outline-none backdrop-blur-xl sm:p-8"
          >
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -right-16 -top-20 h-52 w-52 rounded-full bg-orathum-gold/10 blur-3xl"
            />

            <div className="relative flex items-start justify-between gap-4">
              <div>
                <p className="inline-flex items-center gap-2 rounded-full border border-orathum-gold/15 bg-orathum-gold/[0.05] px-3 py-1.5 text-[0.62rem] font-semibold uppercase tracking-[0.24em] text-orathum-gold/80">
                  <Sparkles className="h-3 w-3" aria-hidden="true" />
                  Tu espacio
                </p>
                <h2
                  id="auth-modal-title"
                  className="mt-4 font-display text-3xl font-medium leading-tight text-orathum-ivory"
                >
                  Guarda tu historial y personaliza tus lecturas.
                </h2>
                <p id="auth-modal-description" className="mt-3 text-sm leading-6 text-orathum-ivory/65">
                  Ingresa para conservar tus lecturas y recibir interpretaciones que recuerden tu camino. Es opcional:
                  también puedes seguir como invitado.
                </p>
              </div>
              <button
                type="button"
                onClick={closeAuthModal}
                aria-label="Cerrar"
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-white/10 bg-white/[0.04] text-orathum-ivory/75 transition-colors hover:border-orathum-gold/30 hover:text-orathum-ivory focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-gold/70 focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-deep"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>

            <div className="relative mt-6 space-y-3">
              <button
                type="button"
                onClick={() => loginWithProvider('google')}
                className="flex w-full items-center justify-center gap-3 rounded-full bg-orathum-ivory px-5 py-3.5 text-sm font-semibold text-orathum-deep transition duration-300 hover:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-gold focus-visible:ring-offset-4 focus-visible:ring-offset-orathum-deep"
              >
                <svg viewBox="0 0 24 24" className="h-4 w-4" aria-hidden="true">
                  <path
                    fill="#4285F4"
                    d="M23.49 12.27c0-.79-.07-1.54-.2-2.27H12v4.51h6.47a5.54 5.54 0 0 1-2.4 3.58v3h3.86c2.26-2.09 3.56-5.17 3.56-8.82z"
                  />
                  <path
                    fill="#34A853"
                    d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.86-3c-1.08.72-2.45 1.16-4.07 1.16-3.13 0-5.78-2.11-6.73-4.96H1.29v3.09A12 12 0 0 0 12 24z"
                  />
                  <path
                    fill="#FBBC05"
                    d="M5.27 14.29A7.2 7.2 0 0 1 4.89 12c0-.8.14-1.57.38-2.29V6.62H1.29A12 12 0 0 0 0 12c0 1.94.47 3.77 1.29 5.38l3.98-3.09z"
                  />
                  <path
                    fill="#EA4335"
                    d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0A12 12 0 0 0 1.29 6.62l3.98 3.09C6.22 6.86 8.87 4.75 12 4.75z"
                  />
                </svg>
                Continuar con Google
              </button>

              <button
                type="button"
                onClick={() => loginWithProvider('apple')}
                className="flex w-full items-center justify-center gap-3 rounded-full border border-white/15 bg-white/[0.05] px-5 py-3.5 text-sm font-semibold text-orathum-ivory transition duration-300 hover:border-orathum-gold/30 hover:bg-white/[0.08] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-gold/70 focus-visible:ring-offset-4 focus-visible:ring-offset-orathum-deep"
              >
                <svg viewBox="0 0 24 24" className="h-4 w-4 fill-current" aria-hidden="true">
                  <path d="M16.37 1.43c0 1.14-.42 2.2-1.26 3.18-.84.98-1.86 1.55-2.94 1.46-.12-1.08.33-2.2 1.14-3.08.81-.88 1.95-1.43 3.06-1.56zM20.7 17.02c-.57 1.32-.84 1.9-1.57 3.06-1.02 1.62-2.46 3.64-4.24 3.66-1.58.02-1.99-1.03-4.13-1.02-2.14.01-2.59 1.04-4.17 1.02-1.78-.02-3.14-1.84-4.16-3.46-2.86-4.55-3.16-9.89-1.4-12.73 1.25-2.02 3.23-3.2 5.09-3.2 1.89 0 3.08 1.04 4.64 1.04 1.51 0 2.43-1.04 4.61-1.04 1.65 0 3.4.9 4.65 2.45-4.09 2.24-3.43 8.08.68 10.22z" />
                </svg>
                Continuar con Apple
              </button>

              <button
                type="button"
                onClick={closeAuthModal}
                className="w-full rounded-full px-5 py-3 text-sm font-medium text-orathum-ivory/65 transition-colors hover:text-orathum-gold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-gold/70 focus-visible:ring-offset-4 focus-visible:ring-offset-orathum-deep"
              >
                Seguir como invitado
              </button>
            </div>

            <p className="relative mt-5 flex items-start gap-2 text-xs leading-5 text-orathum-ivory/50">
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-orathum-gold/60" aria-hidden="true" />
              Solo usamos tu nombre y tu historial de lecturas para personalizar tu experiencia. Puedes salir cuando
              quieras.
            </p>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
