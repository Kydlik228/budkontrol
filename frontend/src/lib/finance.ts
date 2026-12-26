import type { ReceiptType, Report, Request, WorkItem } from '../types'
import { formatQuantity } from './format'
import { count, countReceipts } from './plural'

export const WORK_LIMIT = 15
export const RECEIPT_LIMIT = 15

export const RECEIPT_TYPES: Record<ReceiptType, string> = {
  materials: 'Відшкодування матеріалів',
  car: 'Відшкодування заправлення авто',
  generator: 'Відшкодування витрат на генератор',
}

export const round = (value: number) => Math.round(value * 100) / 100
export const sum = (values: number[]) => round(values.reduce((total, value) => total + value, 0))

// -- Опис заявки --

export const isReceipt = (r: Request) => r.kind === 'receipt'

export const receiptLabel = (r: Pick<Request, 'receiptType'>) =>
  (r.receiptType && RECEIPT_TYPES[r.receiptType]) || 'Відшкодування чеків'

export const requestNo = (r: Request) => (r.legacy ? `${r.legacy.sourceNumber} · Excel` : String(r.id))

export function worksOf(r: Request): WorkItem[] {
  if (isReceipt(r)) return []
  if (r.workItems?.length) return r.workItems
  return r.title ? [{ title: r.title, unit: r.unit ?? '', quantity: r.quantity ?? null, price: null }] : []
}

export const lineAmount = ({ quantity, price }: Pick<WorkItem, 'quantity' | 'price'>) =>
  quantity === null || price === null ? null : Math.round(quantity * Math.round(price * 100)) / 100

export function workSummary(r: Request) {
  if (isReceipt(r)) return receiptLabel(r)
  const works = worksOf(r)
  return works.length > 1 ? `${works[0].title} та ще ${works.length - 1}` : r.title
}

export function workVolume(r: Request) {
  if (isReceipt(r)) return countReceipts(r.receipts?.length ?? 0)
  const works = worksOf(r)
  if (works.length > 1) return count(works.length, 'позиція', 'позиції', 'позицій')
  const [work] = works
  return work?.unit && work.quantity ? `${formatQuantity(work.quantity)} ${work.unit}` : 'не вказано'
}

export const isFlagged = (r: Request | undefined, index: number) => !!r?.workFlags?.includes(index + 1)

export const flagSummary = (r: Request) =>
  r.workFlags?.length ? `Зауваження ВТВ до робіт: ${r.workFlags.map(n => `№${n}`).join(', ')}` : ''

// -- Гроші --

const amounts = (items: { amount: number }[]) => sum(items.map(item => item.amount))
const accepted = (r: Request) => r.reports.filter(report => report.state === 'accepted')

export const paid = (r: Request) => amounts(r.payments)
export const pendingReports = (r: Request) => r.reports.filter(report => report.state === 'pending')
export const pending = (r: Request) => amounts(pendingReports(r))
export const refunded = (r: Request) => amounts(r.refunds)

export function reported(r: Request) {
  if (r.legacy) {
    const added = amounts(accepted(r).filter(report => !report.historical))
    return round(r.legacy.sourceReported + (r.legacy.reportAdjustment ?? 0) + added)
  }
  if (isReceipt(r)) return r.stage === 'approved' ? r.approved : 0
  return amounts(accepted(r))
}

// Треба відзвітувати.
export function outstanding(r: Request) {
  if (!r.legacy) return Math.max(0, round(paid(r) - reported(r) - refunded(r)))
  const { sourceOutstanding, sourcePaid, sourceReported } = r.legacy
  return round(sourceOutstanding + paid(r) - sourcePaid - (reported(r) - sourceReported) - refunded(r))
}

// Треба отримати.
export function due(r: Request) {
  if (!r.legacy) return round(r.approved - paid(r))
  return round(r.legacy.sourceDue + (r.legacy.approvalAdjustment ?? 0) + r.legacy.sourcePaid - paid(r))
}

// На яку суму ще можна подати звіт.
export function available(r: Request) {
  const used = reported(r) + pending(r) + refunded(r)
  if (r.legacy) {
    if (r.legacy.missingRequired) return 0
    const { sourcePaid, sourceReported, sourceOutstanding } = r.legacy
    const closed = Math.max(0, sourcePaid - sourceReported - sourceOutstanding)
    return Math.max(0, round(Math.max(r.approved, paid(r)) - used - closed))
  }
  return !isReceipt(r) && r.stage === 'approved' ? Math.max(0, round(r.approved - used)) : 0
}

// Скільки виконроб може повернути.
export function refundable(r: Request) {
  if (r.legacy) return r.legacy.missingRequired ? 0 : Math.max(0, round(outstanding(r) - pending(r)))
  if (isReceipt(r) || r.stage !== 'approved') return 0
  return Math.max(0, round(paid(r) - reported(r) - pending(r) - refunded(r)))
}

// -- Звіти --

// Погоджена заявка на чеки сама є звітом, незалежно від оплати й проведення.
export function reportEntries(r: Request): Report[] {
  if (!isReceipt(r)) return r.reports
  if (r.stage !== 'approved') return []
  return [{
    id: 'receipt',
    amount: r.approved,
    date: r.review ?? '',
    review: r.review,
    state: 'accepted',
    note: `${receiptLabel(r)} · автоматичний звіт`,
    comment: r.note,
    files: r.files,
    attachments: r.attachments,
    posting: r.posting,
  }]
}

// Погоджені звіти, які бухгалтер проводить в обліковій програмі.
export const postingEntries = (r: Request) => reportEntries(r).filter(report => report.state === 'accepted')

// -- Статус --

export const STATUSES = {
  cancelled: 'Відкликано',
  reconcile: 'Потрібна звірка',
  new: 'На погодженні',
  returned: '❗ На доопрацюванні',
  approved: 'Очікує оплати',
  partial: 'Частково оплачено',
  paid: 'Оплачено · під звітом',
  report: 'Звіт на перевірці',
  balance: 'Залишок під звітом',
  closed: 'Закрито',
  posting: 'Оплачено · очікує проведення',
} as const

export type Status = keyof typeof STATUSES

export function statusOf(r: Request): Status {
  if (r.stage === 'cancelled') return 'cancelled'
  if (r.stage === 'approved') {
    const overReported = !r.legacy && reported(r) + pending(r) + refunded(r) > r.approved + 0.001
    if (due(r) < 0 || overReported) return 'reconcile'
  }
  if (r.legacy && (r.legacy.missingRequired || due(r) < 0 || outstanding(r) < 0)) return 'reconcile'
  if (r.stage === 'new' || r.stage === 'returned') return r.stage
  if (pending(r) > 0) return 'report'
  if (due(r) === 0 && outstanding(r) === 0 && paid(r) > 0) {
    return postingEntries(r).some(report => !report.posting) ? 'posting' : 'closed'
  }
  if (paid(r) === 0) return 'approved'
  if (due(r) > 0) return 'partial'
  return reported(r) > 0 || refunded(r) > 0 ? 'balance' : 'paid'
}
