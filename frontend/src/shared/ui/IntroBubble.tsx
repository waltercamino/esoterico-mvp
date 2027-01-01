import { useCallback, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { AnimatePresence, motion } from 'framer-motion'
import { VolumeX, X } from 'lucide-react'
import { GuardianFrame } from './GuardianFrame'

interface IntroBubbleProps {
  src: string
  onClose?: () => void
}

const EXIT_DURATION_MS = 350

export function IntroBubble({ src, onClose }: IntroBubbleProps) {
  const [visible, setVisible] = useState(true)
  const [isMuted, setIsMuted] = useState(false)
  const videoRef = useRef<HTMLVideoElement>(null)

  const handleClose = useCallback(() => {
    setVisible(false)
  }, [])

  useEffect(() => {
    const video = videoRef.current
    if (!video) return

    // La burbuja nace de una interacción explícita: intentamos reproducir con sonido.
    video.muted = false
    video.volume = 1

    const playWithSound = video.play()
    if (playWithSound && typeof playWithSound.catch === 'function') {
      playWithSound.catch(() => {
        // Si el navegador bloquea el autoplay con sonido, seguimos en silencio
        // para que el video termine y la burbuja pueda cerrarse sola.
        video.muted = true
        setIsMuted(true)
        const playMuted = video.play()
        if (playMuted && typeof playMuted.catch === 'function') {
          playMuted.catch(() => {
            /* Sin reproducción automática: el usuario aún puede cerrar la burbuja. */
          })
        }
      })
    }
  }, [])

  useEffect(() => {
    if (!visible) return

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        handleClose()
      }
    }

    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    window.addEventListener('keydown', handleKeyDown)

    return () => {
      document.body.style.overflow = previousOverflow
      window.removeEventListener('keydown', handleKeyDown)
    }
  }, [visible, handleClose])

  const handleUnmute = () => {
    const video = videoRef.current
    if (!video) return
    video.muted = false
    video.volume = 1
    setIsMuted(false)
    const playPromise = video.play()
    if (playPromise && typeof playPromise.catch === 'function') {
      playPromise.catch(() => {
        video.muted = true
        setIsMuted(true)
      })
    }
  }

  return createPortal(
    <AnimatePresence onExitComplete={() => onClose?.()}>
      {visible && (
        <motion.div
          key="intro-bubble"
          role="dialog"
          aria-modal="true"
          aria-label="Introducción del ritual"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: EXIT_DURATION_MS / 1000 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-orathum-deep/80 px-4 backdrop-blur-md"
          onClick={handleClose}
        >
          <motion.div
            initial={{ scale: 0.9, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.95, opacity: 0 }}
            transition={{ type: 'spring', stiffness: 300, damping: 30 }}
            className="relative"
            style={{
              width: 'min(80dvh, 80vw)',
              height: 'min(80dvh, 80vw)',
              maxWidth: '600px',
              maxHeight: '600px',
            }}
            onClick={(event) => event.stopPropagation()}
          >
            <GuardianFrame size="lg" className="aspect-square h-full w-full !rounded-full">
              <button
                type="button"
                onClick={handleClose}
                className="absolute right-[16%] top-[16%] z-10 flex h-11 w-11 items-center justify-center rounded-sm border border-orathum-ivory/20 bg-orathum-plum/20 text-orathum-ivory/75 transition-colors hover:bg-orathum-plum/40 hover:text-orathum-ivory focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-plum"
                aria-label="Cerrar introducción"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>

              {isMuted && (
                <div className="absolute inset-x-0 bottom-[14%] z-10 flex flex-col items-center gap-1.5 px-6">
                  <button
                    type="button"
                    onClick={handleUnmute}
                    className="inline-flex min-h-11 items-center gap-2 rounded-sm border border-orathum-ivory/20 bg-orathum-ivory/10 px-3 py-2 text-xs font-medium text-orathum-ivory shadow-lg backdrop-blur transition-colors hover:bg-orathum-ivory/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-plum"
                    aria-label="Activar sonido de la introducción"
                  >
                    <VolumeX className="h-4 w-4" aria-hidden="true" />
                    Activar sonido
                  </button>
                  <span className="text-center text-[0.7rem] font-medium text-orathum-ivory/85 [text-shadow:0_1px_4px_rgba(0,0,0,0.8)]">
                    Este ritual tiene sonido
                  </span>
                </div>
              )}

              <video
                ref={videoRef}
                src={src}
                autoPlay
                preload="auto"
                muted={isMuted}
                playsInline
                onEnded={handleClose}
                onVolumeChange={(event) => setIsMuted(event.currentTarget.muted)}
                className="h-full w-full rounded-full object-cover"
              />

              <div className="pointer-events-none absolute bottom-0 left-0 right-0 h-40 rounded-b-full bg-gradient-to-t from-orathum-deep via-orathum-deep/60 to-transparent" />
            </GuardianFrame>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body,
  )
}
