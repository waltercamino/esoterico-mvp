import { AnimatePresence, MotionConfig } from 'framer-motion'
import { BrowserRouter, Route, Routes, useLocation } from 'react-router-dom'
import { ExperiencePage } from '../features/experience/ExperiencePage'
import { HomePage } from '../features/home/HomePage'
import { NotFoundPage } from '../features/not-found/NotFoundPage'
import { PaymentFailurePage } from '../features/payment/PaymentFailurePage'
import { PaymentPendingPage } from '../features/payment/PaymentPendingPage'
import { PaymentSuccessPage } from '../features/payment/PaymentSuccessPage'
import { ResultPage } from '../features/result/ResultPage'
import { TeaserPage } from '../features/teaser/TeaserPage'
import { AudioProvider } from '../shared/ui/AudioController'
import { AuthProvider } from '../shared/ui/AuthController'
import { CinematicLayout } from '../shared/ui/CinematicLayout'

function AppRoutes() {
  const location = useLocation()

  return (
    <CinematicLayout>
      <AnimatePresence mode="wait" initial={false}>
        <Routes location={location} key={location.pathname}>
          <Route path="/" element={<HomePage />} />
          <Route path="/experiencia/:slug" element={<ExperiencePage />} />
          <Route path="/teaser/:orderId" element={<TeaserPage />} />
          <Route path="/resultado/:orderId" element={<ResultPage />} />
          <Route path="/payment/success" element={<PaymentSuccessPage />} />
          <Route path="/payment/failure" element={<PaymentFailurePage />} />
          <Route path="/payment/pending" element={<PaymentPendingPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </AnimatePresence>
    </CinematicLayout>
  )
}

function App() {
  return (
    <MotionConfig reducedMotion="user">
      <BrowserRouter>
        <AuthProvider>
          <AudioProvider>
            <AppRoutes />
          </AudioProvider>
        </AuthProvider>
      </BrowserRouter>
    </MotionConfig>
  )
}

export default App
