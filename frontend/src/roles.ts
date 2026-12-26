import type { Role } from './types'

export const ROLE_LABELS: Record<Role, string> = {
  administrator: 'Адміністратор',
  manager: 'Керівник (ГІП)',
  engineerS: 'Гол. інженер · Саша',
  engineerO: 'Гол. інженер · Олег',
  pto: 'ВТВ',
  accountant: 'Бухгалтер',
  foreman: 'Виконроб',
}
