import { motion } from 'framer-motion'
import { ArrowUpRight, Eye, Hand, Hash, Moon } from 'lucide-react'
import { Link } from 'react-router-dom'
import { fadeUp } from '../../shared/lib/motion'
import type { Experience } from '../../shared/types/api'

const BADGE_STYLES: Record<string, string> = {
  'Primera señal gratis': 'border-orathum-mineral-deep/30 bg-orathum-mineral-deep text-orathum-ivory',
  Popular: 'border-orathum-copper-deep/30 bg-orathum-copper-deep/10 text-orathum-ivory',
  Nuevo: 'border-orathum-plum/30 bg-orathum-plum/10 text-orathum-ivory',
}

interface ExperienceCardProps {
  experience: Experience
  index: number
}

function getExperienceIcon(experience: Experience) {
  const slug = experience.slug.toLowerCase()
  if (slug.includes('numerolog')) {
    return Hash
  }
  if (slug.includes('mano') || experience.input_type === 'image') {
    return Hand
  }
  if (slug.includes('tarot') || slug.includes('astro') || slug.includes('luna')) {
    return Moon
  }
  return Eye
}

function getBadges(experience: Experience): string[] {
  const badges = ['Primera señal gratis']
  if (experience.slug === 'lectura-de-manos') {
    badges.push('Popular')
  } else if (experience.slug === 'numerologia') {
    badges.push('Nuevo')
  }
  return badges
}

export function ExperienceCard({ experience, index }: ExperienceCardProps) {
  const Icon = getExperienceIcon(experience)
  const badges = getBadges(experience)

  return (
    <motion.article variants={fadeUp} whileHover={{ y: -5 }} className="h-full">
      <Link
        to={`/experiencia/${experience.slug}`}
        className="group relative flex h-full flex-col overflow-hidden rounded-sm border border-orathum-stone bg-orathum-stone/70 p-7 shadow-paper transition-[border-color,box-shadow] duration-300 hover:border-orathum-copper/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:p-8"
      >
        <div className="relative flex items-start justify-between gap-4">
          <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full border border-orathum-mineral/50 bg-orathum-ivory/70 text-orathum-copper-deep shadow-[0_0_35px_-12px_rgba(133,136,117,0.3)]">
            <Icon className="h-6 w-6" strokeWidth={1.4} aria-hidden="true" />
          </span>
          <span className="flex flex-wrap justify-end gap-2">
            {badges.map((badge) => (
              <span
                key={badge}
                className={`rounded-full border px-2.5 py-1 text-[0.6rem] font-semibold uppercase tracking-[0.18em] ${
                  BADGE_STYLES[badge] ?? 'border-white/10 bg-white/5 text-orathum-ivory/75'
                }`}
              >
                {badge}
              </span>
            ))}
          </span>
        </div>

        <p className="relative mt-7 text-[0.65rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-ink">
          Experiencia {String(index + 1).padStart(2, '0')}
        </p>
        <h3 className="relative mt-2 text-balance font-display text-3xl font-medium leading-tight text-orathum-graphite sm:text-4xl">
          {experience.name}
        </h3>
        <p className="relative mt-3 line-clamp-3 text-sm leading-7 text-orathum-graphite/75">{experience.description}</p>

        <div className="relative mt-auto flex items-end justify-between gap-4 pt-8">
          <div>
            <p className="text-[0.62rem] font-semibold uppercase tracking-[0.22em] text-orathum-copper-ink">
              Primera señal
            </p>
            <p className="mt-1 font-display text-2xl text-orathum-graphite">Gratis</p>
            <p className="mt-1 text-xs text-orathum-graphite/60">Lectura completa opcional</p>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-sm bg-orathum-copper-deep px-4 py-2.5 text-xs font-semibold text-orathum-ivory transition-colors hover:bg-orathum-plum">
            Comenzar
            <ArrowUpRight
              className="h-3.5 w-3.5 transition-transform duration-300 group-hover:-translate-y-0.5 group-hover:translate-x-0.5"
              aria-hidden="true"
            />
          </span>
        </div>
      </Link>
    </motion.article>
  )
}
