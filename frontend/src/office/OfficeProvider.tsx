import { useMemo } from 'react'
import type { ReactNode } from 'react'
import Button from '../components/Button'
import { OfficeContext } from './OfficeContext'
import { useOfficeData } from './useOfficeData'

export function OfficeProvider({ children }: { children: ReactNode }) {
  const { office, synced, error, refresh, switchRole, logout } = useOfficeData()

  const value = useMemo(() => office && {
    ...office,
    role: office.user.role,
    active: office.requests.filter(r => r.stage !== 'cancelled'),
    synced,
    refresh,
    switchRole,
  }, [office, synced, refresh, switchRole])

  if (!value) {
    return (
      <div className="flex min-h-dvh flex-col items-center justify-center gap-4 p-6 text-muted">
        <p role="status">{error || 'Завантаження…'}</p>
        {error && <Button onClick={() => logout()}>Вийти</Button>}
      </div>
    )
  }
  return <OfficeContext.Provider value={value}>{children}</OfficeContext.Provider>
}
