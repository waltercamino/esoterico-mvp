import { useCallback, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { AnimatePresence, motion } from 'framer-motion'
import { VolumeX, X } from 'lucide-react'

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
          aria-label="Introducción de Lectura de Manos"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: EXIT_DURATION_MS / 1000 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 px-4 backdrop-blur-md"
          onClick={handleClose}
        >
          <motion.div
            initial={{ scale: 0.9, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.95, opacity: 0 }}
            transition={{ type: 'spring', stiffness: 300, damping: 30 }}
            className="relative w-full max-w-[min(32rem,calc((100dvh-2rem)*9/16))] overflow-hidden rounded-[3rem] border border-mystic-gold/20 bg-mystic-950 shadow-[0_0_100px_rgba(212,175,55,0.15)]"
            onClick={(event) => event.stopPropagation()}
          >
            <button
              type="button"
          onClick={handleClose}
              className="absolute right-4 top-4 z-10 flex h-10 w-10 items-center justify-center rounded-full bg-white/10 text-stone-300 transition-colors hover:bg-white/20 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-mystic-gold focus-visible:ring-offset-2 focus-visible:ring-offset-mystic-950"
              aria-label="Cerrar introducción"
            >
              <X className="h-5 w-5" aria-hidden="true" />
            </button>

            {isMuted && (
              <button
                type="button"
                onClick={handleUnmute}
                className="absolute left-4 top-4 z-10 inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-2 text-xs font-medium text-stone-100 backdrop-blur transition-colors hover:bg-white/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-mystic-gold focus-visible:ring-offset-2 focus-visible:ring-offset-mystic-950"
                aria-label="Activar sonido de la introducción"
              >
                <VolumeX className="h-4 w-4" aria-hidden="true" />
                Activar sonido
              </button>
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
              className="aspect-[9/16] max-h-[calc(100dvh-2rem)] w-full rounded-[3rem] object-cover"
            />

            <div className="pointer-events-none absolute bottom-0 left-0 right-0 h-32 rounded-b-[3rem] bg-gradient-to-t from-mystic-950 to-transparent" />
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body,
  )
}
