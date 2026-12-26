import { ROLE_LABELS } from '../roles'
import type { Role } from '../types'

const LABELS: Record<string, string> = { ...ROLE_LABELS, pending: 'Очікує погодження', blocked: 'Заблоковано' }

export const staffRoleLabel = (role: string) => LABELS[role] ?? 'Тестовий кабінет'

// Ролі, які адміністратор призначає працівникам.
export const ASSIGNABLE_ROLES = (['foreman', 'pto', 'accountant', 'manager', 'engineerS', 'engineerO'] as Role[])
  .map(value => ({ value: value as string, label: ROLE_LABELS[value] }))
