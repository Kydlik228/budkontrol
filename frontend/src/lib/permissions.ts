import type { Request, Role } from '../types'
import { available } from './finance'

// Права повторюють правила бекенду: тут вони лише вирішують, які кнопки показати.
export const isAdmin = (role: Role) => role === 'administrator'
export const isPto = (role: Role) => role === 'pto' || isAdmin(role)
export const isAccountant = (role: Role) => role === 'accountant' || isAdmin(role)
export const isManager = (role: Role) => role === 'manager' || isAdmin(role)
export const isForeman = (role: Role) => role === 'foreman'

export const canManageProjects = (role: Role) =>
  ['administrator', 'manager', 'pto', 'engineerS', 'engineerO'].includes(role)

// Команда, якою обмежено головного інженера.
export function ownTeam(role: Role) {
  if (role === 'engineerS') return 'Саша'
  return role === 'engineerO' ? 'Олег' : null
}

// Виконроб змінює заявку, доки її не погоджено.
export const canForemanEdit = (role: Role, r: Request) =>
  isForeman(role) && r.own && ['new', 'returned'].includes(r.stage) && r.approved === 0 &&
  !r.payments.length && !r.reports.length && !r.refunds.length && !r.posting

export const canReport = (role: Role, r: Request) => isForeman(role) && r.own && available(r) > 0

export const canRestore = (role: Role, r: Request) =>
  r.stage === 'cancelled' && !!r.restoreUntil &&
  (isPto(role) || (isForeman(role) && r.own && r.cancelledByRole === 'foreman'))
