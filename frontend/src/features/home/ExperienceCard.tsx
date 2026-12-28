import { motion } from 'framer-motion'
import { ArrowUpRight, Eye, Hand, Hash, Moon } from 'lucide-react'
import { Link } from 'react-router-dom'
import { formatPrice } from '../../shared/lib/format'
import { fadeUp } from '../../shared/lib/motion'
import type { Experience } from '../../shared/types/api'

const BADGE_STYLES: Record<string, string> = {
  Gratis: 'border-emerald-200/20 bg-emerald-200/10 text-emerald-100',
  Popular: 'border-mystic-gold/30 bg-mystic-gold/15 text-mystic-light',
  Nuevo: 'border-sky-200/20 bg-sky-200/10 text-sky-100',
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
  const badges = ['Gratis']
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
  const priceLabel = formatPrice(experience.price, experience.currency)

  return (
    <motion.article variants={fadeUp} whileHover={{ y: -5 }} className="h-full">
      <Link
        to={`/experiencia/${experience.slug}`}
        className="group relative flex h-full flex-col overflow-hidden rounded-[2rem] border border-white/5 bg-gradient-to-b from-white/[0.06] via-white/[0.03] to-white/[0.015] p-7 shadow-[0_30px_80px_-40px_rgba(0,0,0,0.9)] backdrop-blur-xl transition-[border-color,box-shadow] duration-300 hover:border-mystic-gold/35 hover:shadow-glow-gold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-mystic-gold/70 focus-visible:ring-offset-4 focus-visible:ring-offset-mystic-950 sm:p-8"
      >
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-20 -top-24 h-56 w-56 rounded-full bg-mystic-gold/[0.09] opacity-70 blur-3xl transition-opacity duration-500 group-hover:opacity-100"
        />

        <div className="relative flex items-start justify-between gap-4">
          <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl border border-mystic-gold/25 bg-mystic-gold/[0.07] text-mystic-light shadow-[0_0_35px_-12px_rgba(212,175,55,0.5)]">
            <Icon className="h-6 w-6" strokeWidth={1.4} aria-hidden="true" />
          </span>
          <span className="flex flex-wrap justify-end gap-2">
            {badges.map((badge) => (
              <span
                key={badge}
                className={`rounded-full border px-2.5 py-1 text-[0.6rem] font-semibold uppercase tracking-[0.18em] ${
                  BADGE_STYLES[badge] ?? 'border-white/10 bg-white/5 text-stone-300'
                }`}
              >
                {badge}
              </span>
            ))}
          </span>
        </div>

        <p className="relative mt-7 text-[0.65rem] font-semibold uppercase tracking-[0.28em] text-mystic-light/60">
          Experiencia {String(index + 1).padStart(2, '0')}
        </p>
        <h3 className="relative mt-2 text-balance font-display text-3xl font-medium leading-tight text-stone-50 sm:text-4xl">
          {experience.name}
        </h3>
        <p className="relative mt-3 line-clamp-3 text-sm leading-7 text-stone-400">{experience.description}</p>

        <div className="relative mt-auto flex items-end justify-between gap-4 pt-8">
          <div>
            <p className="text-[0.62rem] font-semibold uppercase tracking-[0.22em] text-stone-500">
              Lectura completa
            </p>
            <p className="mt-1 font-display text-2xl text-mystic-light">{priceLabel}</p>
            <p className="mt-1 text-xs text-stone-500">Primera señal gratis</p>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-mystic-gold/25 bg-mystic-gold/[0.08] px-4 py-2.5 text-xs font-semibold text-mystic-light transition duration-300 group-hover:border-mystic-gold/45 group-hover:bg-mystic-gold/[0.14]">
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
