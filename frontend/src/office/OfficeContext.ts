import { createContext, useContext } from 'react'
import type { Office, Request, Role } from '../types'

interface OfficeContextType extends Office {
  role: Role
  active: Request[] // усі заявки, крім кошика
  synced: string // коли востаннє отримано дані
  refresh: () => Promise<Office>
  switchRole: (role: string) => Promise<Office>
}

export const OfficeContext = createContext<OfficeContextType | null>(null)

export function useOffice() {
  const context = useContext(OfficeContext)
  if (!context) throw new Error('useOffice має використовуватись всередині OfficeProvider')
  return context
}
