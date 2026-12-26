import { downloadCsv } from '../lib/csv'
import {
  STATUSES, due, isReceipt, lineAmount, outstanding, paid, postingEntries, receiptLabel, reported, requestNo, statusOf, workVolume,
  worksOf,
} from '../lib/finance'
import { formatDate } from '../lib/format'
import type { Request } from '../types'

const HEADER = [
  '№ заявки', 'Головний інженер', 'Виконроб', 'Виконавець', 'Назва об’єкта', 'Дата заявки', 'Тип заявки',
  'Назва роботи / чеки', 'Одиниця виміру', 'Кількість', 'Ціна за од.', 'Сума за роботу', 'Сума заявки', 'Погоджено',
  'Отримав', 'Дата останньої видачі', 'Треба отримати', 'Відзвітував', 'Дата погодження останнього звіту',
  'Треба відзвітувати', 'Статус', 'Облікова програма',
]

export const lastReview = (r: Request) =>
  isReceipt(r) ? r.review : r.reports.filter(report => report.state === 'accepted').at(-1)?.review

function postingState(r: Request) {
  const entries = postingEntries(r)
  if (!entries.length) return ''
  return entries.every(entry => entry.posting) ? 'Проведено' : 'Очікує'
}

export function requestRow(r: Request) {
  const works = worksOf(r)
  return [
    requestNo(r), r.team, r.person, r.executor, r.project, formatDate(r.created),
    isReceipt(r) ? receiptLabel(r) : 'Роботи',
    isReceipt(r) ? workVolume(r) : works.map(work => work.title).join(' | '),
    works.map(work => work.unit).join(' | '),
    works.map(work => work.quantity ?? '').join(' | '),
    works.map(work => work.price ?? '').join(' | '),
    works.map(work => lineAmount(work) ?? '').join(' | '),
    r.amount, r.approved, paid(r), formatDate(r.payments.at(-1)?.date), r.stage === 'approved' ? due(r) : '',
    reported(r), formatDate(lastReview(r)), outstanding(r), STATUSES[statusOf(r)], postingState(r),
  ]
}

export const exportRequests = (requests: Request[]) =>
  downloadCsv([HEADER, ...requests.map(requestRow)], 'budkontrol-reiestr.csv')
