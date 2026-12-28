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

    const playPromise = video.play()
    if (playPromise && typeof playPromise.catch === 'function') {
      playPromise.catch(() => {
        /* El autoplay puede estar bloqueado; el vídeo queda como póster. */
      })
    }
  }, [])

  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 -z-10 overflow-hidden bg-gray-950">
      <video
        ref={videoRef}
        className="h-full w-full object-cover"
        autoPlay
        muted
        loop
        playsInline
        preload="auto"
        poster={poster}
      >
        <source src={src} type="video/mp4" />
      </video>

      {/* Overlays para asegurar la legibilidad del texto */}
      <div className="absolute inset-0 bg-black/55" />
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_50%_38%,transparent_0%,rgba(3,7,18,0.62)_78%)]" />
      <div className="absolute inset-x-0 top-0 h-44 bg-gradient-to-b from-gray-950/85 to-transparent" />
      <div className="absolute inset-x-0 bottom-0 h-56 bg-gradient-to-t from-gray-950 via-gray-950/70 to-transparent" />
    </div>
  )
}
