import { useState } from 'react'
import { requestNo, statusOf, worksOf } from '../lib/finance'
import type { Status } from '../lib/finance'
import { readSetting, saveSetting } from '../lib/storage'
import type { Request } from '../types'

export type SortOrder = 'asc' | 'desc'

export interface FilterValues {
  query: string
  project: string
  status: Status | ''
  person: string
  team: string
}

const EMPTY: FilterValues = { query: '', project: '', status: '', person: '', team: '' }
const ORDER_KEY = 'budkontrolNumberOrder'

export function compareByNumber(order: SortOrder) {
  const direction = order === 'asc' ? 1 : -1
  return (a: Request, b: Request) => {
    const first = String(a.legacy?.sourceNumber ?? a.id)
    const second = String(b.legacy?.sourceNumber ?? b.id)
    const difference = Number(first) - Number(second)
    const result = Number.isFinite(difference) ? difference : first.localeCompare(second, 'uk', { numeric: true })
    return direction * (result || a.id - b.id)
  }
}

function matchesQuery(r: Request, query: string) {
  const text = query.trim().toLowerCase()
  const fields = [r.id, requestNo(r), r.project, r.title, r.person, ...worksOf(r).flatMap(work => [work.title, work.unit])]
  return !text || fields.some(field => String(field).toLowerCase().includes(text))
}

// Пошук, фільтри й сортування реєстру. Порядок номерів браузер пам'ятає.
export function useFilters(defaultOrder: SortOrder = 'desc') {
  const [values, setValues] = useState(EMPTY)
  const [order, setOrderState] = useState<SortOrder>(() => (readSetting(ORDER_KEY) as SortOrder) || defaultOrder)

  const change = (next: Partial<FilterValues>) => setValues(current => ({ ...current, ...next }))
  const setOrder = (next: SortOrder) => {
    saveSetting(ORDER_KEY, next)
    setOrderState(next)
  }
  const apply = (requests: Request[]) => requests
    .filter(r => (!values.project || r.project === values.project) &&
      (!values.status || statusOf(r) === values.status) &&
      (!values.person || r.person === values.person) &&
      (!values.team || r.team === values.team) &&
      matchesQuery(r, values.query))
    .sort(compareByNumber(order))

  return { values, change, order, setOrder, apply }
}

export type Filters = ReturnType<typeof useFilters>
