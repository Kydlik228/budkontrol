import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { apiPost, getToken, removeToken, saveToken } from '../api'
import { AuthContext } from './AuthContext'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [isLoggedIn, setIsLoggedIn] = useState(() => !!getToken())

  const login = (token: string) => {
    saveToken(token)
    setIsLoggedIn(true)
  }

  const forget = () => {
    removeToken()
    setIsLoggedIn(false)
  }

  const logout = async () => {
    try {
      await apiPost('/logout', {})
    } catch {
      // Навіть без зв'язку виходимо на цьому пристрої.
    } finally {
      forget()
    }
  }

  useEffect(() => {
    window.addEventListener('auth:logout', forget)
    return () => window.removeEventListener('auth:logout', forget)
  }, [])

  return <AuthContext.Provider value={{ isLoggedIn, login, logout }}>{children}</AuthContext.Provider>
}
