import { useCallback, useMemo } from 'react'
import type { ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import Button from '../components/Button'
import { OfficeContext } from './OfficeContext'
import { useOfficeData } from './useOfficeData'
import { usePaymentDrafts } from './usePaymentDrafts'

const UNSAVED = 'Є незаписані суми в списку оплат. Перейти без збереження?'

export function OfficeProvider({ children }: { children: ReactNode }) {
  const { office, synced, error, refresh, switchRole: openRole, logout } = useOfficeData()
  const { paymentDrafts, setPaymentDraft, clearPaymentDrafts } = usePaymentDrafts()
  const navigate = useNavigate()
  const hasDrafts = Object.keys(paymentDrafts).length > 0

  const switchRole = useCallback(async (role: string) => {
    if (hasDrafts && !confirm(UNSAVED)) return
    clearPaymentDrafts()
    // Поточної сторінки може не бути в меню іншої ролі.
    navigate('/')
    await openRole(role).catch(() => {}) // помилку покаже сам кабінет
  }, [hasDrafts, clearPaymentDrafts, navigate, openRole])

  const value = useMemo(() => office && {
    ...office,
    role: office.user.role,
    active: office.requests.filter(r => r.stage !== 'cancelled'),
    synced,
    refresh,
    paymentDrafts,
    setPaymentDraft,
    switchRole,
  }, [office, synced, refresh, paymentDrafts, setPaymentDraft, switchRole])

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
