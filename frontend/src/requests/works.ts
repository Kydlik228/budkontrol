import { round, worksOf } from '../lib/finance'
import type { Request, WorkItem } from '../types'

// Рядок форми: усі значення текстом, як їх вводить людина.
export interface WorkRow {
  title: string
  unit: string
  quantity: string
  price: string
}

export const EMPTY_WORK: WorkRow = { title: '', unit: '', quantity: '', price: '' }

export function toWorkRows(request?: Request): WorkRow[] {
  const rows = request ? worksOf(request).map(work => ({
    title: work.title,
    unit: work.unit,
    quantity: String(work.quantity ?? ''),
    price: String(work.price ?? ''),
  })) : []
  return rows.length ? rows : [EMPTY_WORK]
}

export function rowAmount({ quantity, price }: WorkRow) {
  const amount = Number(quantity) * Math.round(Number(price) * 100)
  return Number.isFinite(amount) && Number(quantity) > 0 && amount >= 0 ? Math.round(amount) / 100 : 0
}

export function parseWorks(rows: WorkRow[]): WorkItem[] {
  const works = rows.flatMap((row, index) => {
    const title = row.title.trim()
    const unit = row.unit.trim()
    if (![title, unit, row.quantity, row.price].some(Boolean)) return []
    const quantity = Number(row.quantity)
    const price = Number(row.price)
    if (!title || !unit || !(quantity > 0) || !row.price || !(price >= 0) || !Number.isFinite(quantity * price)) {
      throw new Error(`Рядок ${index + 1}: заповніть роботу, одиницю, кількість і ціну.`)
    }
    return { title, unit, quantity, price: round(price) }
  })
  if (!works.length) throw new Error('Заповніть хоча б один рядок робіт.')
  return works
}
