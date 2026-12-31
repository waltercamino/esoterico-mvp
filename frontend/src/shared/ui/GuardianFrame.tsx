import type { ReactNode } from 'react'

type GuardianFrameSize = 'sm' | 'md' | 'lg' | number

interface GuardianFrameProps {
  src?: string
  children?: ReactNode
  size?: GuardianFrameSize
  alt?: string
  className?: string
  loading?: 'lazy' | 'eager'
}

const SIZE_CLASSES: Record<'sm' | 'md' | 'lg', string> = {
  sm: 'w-16 sm:w-[4.5rem]',
  md: 'w-28 sm:w-32',
  lg: 'w-full',
}

const FRAME_CLASSES = 'relative overflow-hidden vitrine-arch bg-orathum-plum p-2.5'

function getGuardianSources(src: string) {
  const base = src.replace(/\.(avif|webp|png|jpe?g)$/i, '')
  return {
    avif: `${base}.avif`,
    webp: `${base}.webp`,
    png: `${base}.png`,
  }
}

export function GuardianFrame({
  src = '/guardian.png',
  children,
  size = 'md',
  alt = '',
  className = '',
  loading = 'lazy',
}: GuardianFrameProps) {
  const isNumericSize = typeof size === 'number'
  const sizeClass = isNumericSize ? '' : SIZE_CLASSES[size]
  const isSquare = src.includes('guardian-square')
  const sources = getGuardianSources(src)
  const imageClass = `block w-full vitrine-arch object-cover ${
    isSquare ? 'aspect-square object-center' : 'aspect-[4/5] object-top'
  }`

  return (
    <div
      className={`${FRAME_CLASSES} ${sizeClass} ${className}`.trim()}
      style={isNumericSize ? { width: size } : undefined}
    >
      {children ?? (
        <picture>
          <source srcSet={sources.avif} type="image/avif" />
          <source srcSet={sources.webp} type="image/webp" />
          <img
            src={sources.png}
            alt={alt}
            width={1024}
            height={isSquare ? 1024 : 1280}
            loading={loading}
            decoding="async"
            draggable={false}
            className={imageClass}
          />
        </picture>
      )}
    </div>
  )
}
