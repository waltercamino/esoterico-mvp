import { motion } from 'framer-motion'
import { ArrowLeft, MoonStar } from 'lucide-react'
import { Link } from 'react-router-dom'
import { pageVariants } from '../../shared/lib/motion'
import { usePageTitle } from '../../shared/lib/usePageTitle'

export function NotFoundPage() {
  usePageTitle('Página no encontrada')

  return (
    <motion.main
      variants={pageVariants}
      initial="initial"
      animate="animate"
      exit="exit"
      className="mx-auto flex min-h-[58vh] w-full max-w-2xl flex-col items-center justify-center px-5 pb-20 text-center sm:px-8"
    >
      <span className="flex h-14 w-14 items-center justify-center rounded-full border border-orathum-copper/20 bg-orathum-copper/5 text-orathum-copper-deep">
        <MoonStar className="h-6 w-6" strokeWidth={1.5} aria-hidden="true" />
      </span>
      <p className="mt-6 text-[0.68rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-deep/65">Error 404</p>
      <h1 className="mt-4 text-balance font-display text-4xl font-medium text-orathum-graphite sm:text-5xl">
        Este sendero aún no fue revelado.
      </h1>
      <p className="mt-4 max-w-md text-pretty text-sm leading-7 text-orathum-graphite/65">
        La página que buscas no existe o cambió de lugar. Vuelve al inicio para continuar tu lectura.
      </p>
      <Link
        to="/"
        className="mt-8 inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-sm bg-orathum-copper-deep px-5 py-3 text-sm font-semibold text-orathum-ivory transition-colors hover:bg-orathum-plum focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:w-auto"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Volver al inicio
      </Link>
    </motion.main>
  )
}
