import { due, pendingReports, postingEntries, statusOf } from '../lib/finance'
import { canManageProjects, canReport, canRestore, isAccountant, isAdmin, isForeman, isManager, isPto } from '../lib/permissions'
import type { Office, Request, Role } from '../types'

export interface NavItem {
  path: string
  title: string
  icon: string // лінії SVG-іконки
  allowed: (role: Role) => boolean
  count?: (requests: Request[], role: Role) => number
}

const everyone = () => true
const isOffice = (role: Role) => !isForeman(role)

const LIST_ICON = 'M6 3h12a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2M8 8h8M8 12h8M8 16h6'
const CARD_ICON = 'M5 5h14a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2M3 9h18M16 15h2'
const REPORT_ICON = 'M5 3h10l4 4v14H5zM14 3v5h5M8 12h8m-8 4h6'

// Порядок пунктів у меню.
export const NAV_ITEMS: NavItem[] = [
  { path: '/', title: 'Огляд', icon: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z', allowed: everyone },
  { path: '/requests', title: 'Реєстр заявок', icon: LIST_ICON, allowed: everyone },
  {
    path: '/closed', title: 'Закриті заявки', icon: LIST_ICON, allowed: everyone,
    count: requests => requests.filter(r => statusOf(r) === 'closed').length,
  },
  {
    path: '/approvals', title: 'Погодження заявок', icon: 'M9 11l2 2 4-4M4 5h16v15H4zM8 3v4m8-4v4', allowed: isPto,
    count: requests => requests.filter(r => r.stage === 'new').length,
  },
  {
    path: '/reports', title: 'Погодження звітів', icon: REPORT_ICON, allowed: role => isForeman(role) || isPto(role),
    count: (requests, role) => requests.filter(r => (isForeman(role) ? canReport(role, r) : pendingReports(r).length > 0)).length,
  },
  {
    path: '/trash', title: 'Кошик', icon: 'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7', allowed: role => isForeman(role) || isPto(role),
    count: (requests, role) => requests.filter(r => canRestore(role, r)).length,
  },
  {
    path: '/payments', title: 'Оплата для бухгалтерії', icon: CARD_ICON, allowed: isAccountant,
    count: requests => requests.filter(r => r.stage === 'approved' && due(r) > 0).length,
  },
  {
    path: '/posting', title: 'Звіти · Облікова програма', icon: REPORT_ICON, allowed: isOffice,
    count: requests => requests.flatMap(r => [...postingEntries(r), ...(r.corrections ?? [])]).filter(item => !item.posting).length,
  },
  { path: '/issued', title: 'Видано', icon: CARD_ICON, allowed: isOffice },
  { path: '/reported', title: 'Відзвітовано', icon: REPORT_ICON, allowed: isOffice },
  { path: '/history', title: 'Історія операцій', icon: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M12 7v5l3 2', allowed: isOffice },
  { path: '/projects', title: 'Об’єкти', icon: 'M3 21V7l9-4v18M12 9h9v12M6 10h3m-3 4h3m-3 4h3m6-5h3m-3 4h3', allowed: canManageProjects },
  { path: '/staff', title: 'Працівники та доступ', icon: 'M3 21v-4a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4v4M12 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8', allowed: isAdmin },
  { path: '/backup', title: 'Резервні копії', icon: 'M6 3h12a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2M8 7h8M8 16h8m-4-7v5', allowed: isManager },
  { path: '/help', title: 'Довідка', icon: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M9 9a3 3 0 1 1 3 3v2m0 3h.01', allowed: everyone },
]

export function navTitle(item: NavItem, { user }: Pick<Office, 'user'>) {
  if (user.role !== 'foreman') return item.title
  if (item.path === '/') return 'Головна'
  if (item.path === '/reports') return 'Відзвітуватися'
  if (item.path === '/requests') return user.tester ? 'Спільні тестові заявки' : 'Мої заявки'
  return item.title
}
