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
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 -z-10 overflow-hidden bg-mystic-900">
      <video
        ref={videoRef}
        className="absolute inset-0 h-full w-full object-cover opacity-80"
        autoPlay
        muted
        loop
        playsInline
        preload="auto"
        poster={poster}
      >
        <source src={src} type="video/mp4" />
      </video>

      {/* Overlays ligeros: centro transparente para lucir el vídeo, bordes oscuros para legibilidad */}
      <div className="absolute inset-0 bg-gradient-to-b from-gray-950/60 via-transparent to-gray-950/90" />
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,transparent_0%,rgba(3,7,18,0.8)_100%)]" />
    </div>
  )
}
