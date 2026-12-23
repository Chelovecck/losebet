import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import api, { ensureCsrf, resetCsrf } from '../api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false

    async function bootstrap() {
      await ensureCsrf()
      try {
        const { data } = await api.get('/auth/me/')
        if (!cancelled) setUser(data)
      } catch {
        if (!cancelled) setUser(null)
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    bootstrap()
    return () => {
      cancelled = true
    }
  }, [])

  const login = useCallback(async (username, password) => {
    await ensureCsrf()
    const { data } = await api.post('/auth/login/', { username, password })
    setUser(data)
    return data
  }, [])

  const register = useCallback(async (payload) => {
    await ensureCsrf()
    const { data } = await api.post('/auth/register/', payload)
    return data
  }, [])

  const logout = useCallback(async () => {
    try {
      await api.post('/auth/logout/')
    } finally {
      resetCsrf()
      setUser(null)
    }
  }, [])

  const value = useMemo(
    () => ({
      user,
      loading,
      login,
      register,
      logout,
      isStaff: Boolean(user && (user.is_staff || user.is_superuser)),
    }),
    [user, loading, login, register, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth должен использоваться внутри AuthProvider')
  }
  return context
}
