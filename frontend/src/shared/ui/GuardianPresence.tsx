interface GuardianPresenceProps {
  variant: 'hero' | 'loading' | 'subtle'
  className?: string
}

const GUARDIAN_SOURCES = {
  hero: {
    avif: '/guardian.avif',
    webp: '/guardian.webp',
    png: '/guardian.png',
    width: 1024,
    height: 1280,
    alt: 'Guardián de ORATHUM con las palmas juntas y una luz dorada',
  },
  subtle: {
    avif: '/guardian.avif',
    webp: '/guardian.webp',
    png: '/guardian.png',
    width: 1024,
    height: 1280,
    alt: '',
  },
  loading: {
    avif: '/guardian-square.avif',
    webp: '/guardian-square.webp',
    png: '/guardian-square.png',
    width: 1024,
    height: 1024,
    alt: '',
  },
} as const

export function GuardianPresence({ variant, className = '' }: GuardianPresenceProps) {
  const source = GUARDIAN_SOURCES[variant]

  return (
    <picture>
      <source srcSet={source.avif} type="image/avif" />
      <source srcSet={source.webp} type="image/webp" />
      <img
        src={source.png}
        alt={source.alt}
        width={source.width}
        height={source.height}
        loading={variant === 'loading' ? 'eager' : 'lazy'}
        decoding="async"
        draggable={false}
        className={className}
      />
    </picture>
  )
}
