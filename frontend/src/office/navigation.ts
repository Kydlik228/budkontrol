import type { Office, Role } from '../types'

export interface NavItem {
  path: string
  title: string
  icon: string // вміст SVG-іконки
  allowed: (role: Role) => boolean
  count?: (office: Office) => number
}

const everyone = () => true

export const HELP: NavItem = {
  path: '/help',
  title: 'Довідка',
  icon: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M9 9a3 3 0 1 1 3 3v2m0 3h.01',
  allowed: everyone,
}

// Порядок пунктів у меню.
export const NAV_ITEMS: NavItem[] = [HELP]

export function navTitle(item: NavItem, office: Office) {
  if (office.user.role !== 'foreman') return item.title
  if (item.path === '/') return 'Головна'
  if (item.path === '/reports') return 'Відзвітуватися'
  if (item.path === '/requests') return office.user.tester ? 'Спільні тестові заявки' : 'Мої заявки'
  return item.title
}
