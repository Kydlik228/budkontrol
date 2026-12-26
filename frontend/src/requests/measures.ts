import { due, outstanding, paid, reported } from '../lib/finance'
import { money } from '../lib/format'
import type { Request } from '../types'

export interface Measure {
  label: string
  hint: string
  color: string
  value: (r: Request) => number
}

export const RECEIVED: Measure = {
  label: 'Отримав', hint: 'Усі фактичні видачі', color: 'bg-[#e5f4ed]! text-[#17664d]!', value: paid,
}
export const DUE: Measure = {
  label: 'Треба отримати', hint: 'Лише погоджені заявки', color: 'bg-[#fff0d4]! text-[#7a4a0a]!', value: due,
}

// Чотири головні суми заявки. Колір кожної однаковий на всіх сторінках.
export const MEASURES: Measure[] = [
  RECEIVED,
  DUE,
  { label: 'Відзвітував', hint: 'Погоджені звіти', color: 'bg-[#e9e4fa]! text-[#67449c]!', value: reported },
  { label: 'Треба відзвітувати', hint: 'Незакритий залишок', color: 'bg-[#e0ebfa]! text-[#204f8b]!', value: outstanding },
]

// Доки заявку не погоджено, невідомо, скільки за неї треба отримати.
export const formatMeasure = (measure: Measure, r: Request) =>
  measure === DUE && r.stage !== 'approved' ? '—' : money(measure.value(r))
