import { useEffect } from 'react'
import { motion } from 'framer-motion'
import { AlertCircle, ArrowLeft } from 'lucide-react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { pageVariants } from '../../shared/lib/motion'
import { getReturnOrderId } from '../../shared/lib/paymentReturn'
import { clearRememberedOrder } from '../../shared/lib/session'
import { usePageTitle } from '../../shared/lib/usePageTitle'
import { LoadingRitual } from '../../shared/ui/LoadingRitual'

export function PaymentSuccessPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const orderId = getReturnOrderId(searchParams)

  usePageTitle('Pago recibido')

  useEffect(() => {
    if (!orderId) {
      return
    }
    clearRememberedOrder()
    navigate(`/resultado/${orderId}`, { replace: true })
  }, [navigate, orderId])

  if (orderId) {
    return (
      <motion.main variants={pageVariants} initial="initial" animate="animate" exit="exit">
        <LoadingRitual title="Pago recibido" subtitle="Estamos abriendo tu lectura completa..." />
      </motion.main>
    )
  }

  return (
    <motion.main
      variants={pageVariants}
      initial="initial"
      animate="animate"
      exit="exit"
      className="mx-auto flex min-h-[58vh] w-full max-w-2xl flex-col items-center justify-center px-5 pb-20 text-center sm:px-8"
    >
      <span className="flex h-14 w-14 items-center justify-center rounded-full border border-orathum-mineral-deep/30 bg-orathum-mineral-deep/10 text-orathum-mineral-deep">
        <AlertCircle className="h-6 w-6" strokeWidth={1.5} aria-hidden="true" />
      </span>
      <p className="mt-6 text-[0.68rem] font-semibold uppercase tracking-[0.28em] text-orathum-copper-deep/65">
        Pago recibido
      </p>
      <h1 className="mt-4 text-balance font-display text-4xl font-medium text-orathum-graphite sm:text-5xl">
        No pudimos identificar tu lectura.
      </h1>
      <p className="mt-4 max-w-md text-pretty text-sm leading-7 text-orathum-graphite/65">
        Si completaste el pago, no cierres esta sesión: vuelve a abrir el enlace de tu lectura desde el mismo
        dispositivo. Si aún no comenzaste, puedes iniciar un nuevo ritual.
      </p>
      <div className="mt-8 flex flex-col items-center gap-3 sm:flex-row">
        <Link
          to="/experiencia/lectura-de-manos"
          className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-sm bg-orathum-copper-deep px-5 py-3 text-sm font-semibold text-orathum-ivory transition-colors hover:bg-orathum-plum focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:w-auto"
        >
          Comenzar una lectura
        </Link>
        <Link
          to="/"
          className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-sm border border-orathum-stone/40 bg-orathum-stone/20 px-5 py-3 text-sm font-medium text-orathum-graphite/75 transition-colors hover:border-orathum-copper/40 hover:text-orathum-copper-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orathum-copper-deep focus-visible:ring-offset-2 focus-visible:ring-offset-orathum-ivory sm:w-auto"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Volver al inicio
        </Link>
      </div>
    </motion.main>
  )
}
