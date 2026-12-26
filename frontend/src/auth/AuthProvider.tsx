import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { apiPost, getToken, removeToken, saveToken } from '../api'
import { closeMiniApp } from '../telegram/miniApp'
import { AuthContext } from './AuthContext'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [isLoggedIn, setIsLoggedIn] = useState(() => !!getToken())

  const login = useCallback((token: string) => {
    removeToken()
    saveToken(token)
    setIsLoggedIn(true)
  }, [])

  const forget = useCallback(() => {
    removeToken()
    setIsLoggedIn(false)
  }, [])

  const logout = useCallback(async () => {
    try {
      await apiPost('/logout', {})
    } catch {
      // Навіть без зв'язку виходимо на цьому пристрої.
    } finally {
      closeMiniApp()
      forget()
    }
  }, [forget])

  useEffect(() => {
    window.addEventListener('auth:logout', forget)
    return () => window.removeEventListener('auth:logout', forget)
  }, [forget])

  const value = useMemo(() => ({ isLoggedIn, login, logout }), [isLoggedIn, login, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
