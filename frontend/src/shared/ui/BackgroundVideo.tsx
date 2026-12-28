import { useEffect, useRef } from 'react'

interface BackgroundVideoProps {
  src?: string
  poster?: string
}

export function BackgroundVideo({ src = '/welcome-ritual.mp4', poster }: BackgroundVideoProps) {
  const videoRef = useRef<HTMLVideoElement>(null)

  useEffect(() => {
    const video = videoRef.current
    if (!video) return

    // Algunos navegadores no respetan el atributo `muted` de React,
    // por eso lo forzamos vía propiedad del DOM antes de reproducir.
    video.muted = true
    video.defaultMuted = true
    video.setAttribute('muted', '')
    video.playsInline = true

    const tryPlay = () => {
      const playPromise = video.play()
      if (playPromise && typeof playPromise.catch === 'function') {
        playPromise.catch(() => {
          /* El autoplay puede estar bloqueado; el vídeo queda como póster. */
        })
      }
    }

    tryPlay()
    video.addEventListener('loadeddata', tryPlay)
    return () => {
      video.removeEventListener('loadeddata', tryPlay)
    }
  }, [])

  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 z-[-1] overflow-hidden bg-mystic-950">
      <video
        ref={videoRef}
        className="absolute inset-0 h-full w-full object-cover"
        autoPlay
        muted
        loop
        playsInline
        preload="auto"
        poster={poster}
      >
        <source src={src} type="video/mp4" />
      </video>

      {/* Overlays ligeros: centro transparente para que la gitana sea visible */}
      <div className="absolute inset-0 bg-black/30" />
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_center,transparent_38%,rgba(2,2,3,0.6)_100%)]" />
      <div className="absolute inset-x-0 top-0 h-32 bg-gradient-to-b from-mystic-950/55 to-transparent" />
      <div className="absolute inset-x-0 bottom-0 h-56 bg-gradient-to-t from-mystic-950/85 via-mystic-950/25 to-transparent" />
    </div>
  )
}
