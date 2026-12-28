/* eslint-disable react-refresh/only-export-components */
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { API_BASE_URL, apiRequest } from '../lib/api'
import type { User } from '../types/api'

export type SocialProvider = 'google' | 'apple'

interface AuthContextValue {
  user: User | null
  isLoading: boolean
  isAuthModalOpen: boolean
  openAuthModal: () => void
  closeAuthModal: () => void
  loginWithProvider: (provider: SocialProvider) => void
  logout: () => Promise<void>
  refresh: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

interface AuthProviderProps {
  children: ReactNode
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false)

  const refresh = useCallback(async () => {
    try {
      const data = await apiRequest<User | null>('/auth/me')
      setUser(data ?? null)
    } catch {
      setUser(null)
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const openAuthModal = useCallback(() => setIsAuthModalOpen(true), [])
  const closeAuthModal = useCallback(() => setIsAuthModalOpen(false), [])

  const loginWithProvider = useCallback((provider: SocialProvider) => {
    const currentPath = `${window.location.pathname}${window.location.search}` || '/'
    const redirectTo = currentPath.startsWith('/') ? currentPath : '/'
    window.location.assign(
      `${API_BASE_URL}/api/v1/auth/${provider}/login?redirect_to=${encodeURIComponent(redirectTo)}`
    )
  }, [])

  const logout = useCallback(async () => {
    try {
      await apiRequest('/auth/logout', { method: 'POST' })
    } catch {
      // La sesión local se limpia igualmente aunque el servidor no responda.
    }
    setUser(null)
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isLoading,
      isAuthModalOpen,
      openAuthModal,
      closeAuthModal,
      loginWithProvider,
      logout,
      refresh,
    }),
    [user, isLoading, isAuthModalOpen, openAuthModal, closeAuthModal, loginWithProvider, logout, refresh]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth debe usarse dentro de AuthProvider')
  }
  return context
}
