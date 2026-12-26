import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, apiGet, getOpenedRole, saveOpenedRole } from '../api'
import { useAuth } from '../auth/AuthContext'
import { findTeam } from '../lib/teams'
import type { Office } from '../types'

const REFRESH_MS = 10_000

async function loadOffice(): Promise<Office> {
  const office = await apiGet<Office>('/office')
  return { ...office, requests: office.requests.map(r => ({ ...r, team: findTeam(r, office.directory) })) }
}

// Завантажує дані кабінету після входу та оновлює їх кожні 10 секунд.
export function useOfficeData() {
  const { logout } = useAuth()
  const [office, setOffice] = useState<Office | null>(null)
  const [synced, setSynced] = useState('')
  const [error, setError] = useState('')
  const lastRequest = useRef(0)
  const lastData = useRef('')

  const refresh = useCallback(async () => {
    const number = ++lastRequest.current
    try {
      const next = await loadOffice()
      // Відповідь на старіший запит не має перекрити новішу.
      if (number === lastRequest.current) {
        const data = JSON.stringify(next)
        if (data !== lastData.current) setOffice(next)
        lastData.current = data
        setSynced(`Оновлено ${new Date().toLocaleTimeString('uk-UA')}`)
        setError('')
      }
      return next
    } catch (err) {
      setSynced('Зв’язок втрачено')
      setError(err instanceof Error ? err.message : 'Сервер недоступний')
      // Адміністратора могли позбавити права відкривати інші кабінети.
      if (err instanceof ApiError && err.status === 403 && getOpenedRole()) await logout()
      throw err
    }
  }, [logout])

  const switchRole = useCallback(async (role: string) => {
    saveOpenedRole(role)
    lastData.current = ''
    setOffice(null)
    return refresh()
  }, [refresh])

  useEffect(() => {
    const update = () => {
      if (!document.hidden) refresh().catch(() => {})
    }
    update()
    const timer = setInterval(update, REFRESH_MS)
    document.addEventListener('visibilitychange', update)
    return () => {
      clearInterval(timer)
      document.removeEventListener('visibilitychange', update)
    }
  }, [refresh])

  return { office, synced, error, refresh, switchRole, logout }
}
