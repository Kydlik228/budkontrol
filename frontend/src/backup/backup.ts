import { downloadBlob } from '../lib/download'
import {
  STATUSES, due, lineAmount, outstanding, paid, postingEntries, receiptLabel, reported, statusOf, worksOf,
} from '../lib/finance'
import { TEAMS } from '../lib/teams'
import type { Office, Report, Request } from '../types'
import { createXlsx } from './xlsx'
import type { Sheet } from './xlsx'

type BackupData = Pick<Office, 'requests' | 'directory' | 'projects'>

const REPORT_STATES: Record<Report['state'], string> = {
  pending: 'На перевірці', accepted: 'Погоджено', rejected: 'Повернуто', moved: 'Перенесено',
}

const REGISTER_HEADER = [
  '№ заявки', 'Головний інженер', 'Виконроб', 'Об’єкт', 'Дата заявки', 'Виконавець', 'Роботи', 'Сума заявки', 'Погоджено',
  'Отримав', 'Треба отримати', 'Відзвітував', 'Треба відзвітувати', 'Статус', 'Дата погодження',
  'Дата необхідної оплати', 'Додатковий опис', 'Коментар ВТВ', 'Документи',
]

const registerRow = (r: Request) => [
  r.id, r.team, r.person, r.project, r.created, r.executor, worksOf(r).map(work => work.title).join(' | '), r.amount,
  r.approved, paid(r), due(r), reported(r), outstanding(r), STATUSES[statusOf(r)], r.review, r.due, r.description,
  r.note, r.files.join(' | '),
]

// Окремий аркуш на кожного головного інженера і на кожен вид операцій.
export function backupSheets({ requests, directory, projects }: BackupData): Sheet[] {
  return [
    ...TEAMS.map(team => ({
      name: `Реєстр ${team}`,
      rows: [REGISTER_HEADER, ...requests.filter(r => r.team === team).map(registerRow)],
    })),
    {
      name: 'Роботи',
      rows: [
        ['№ заявки', 'Головний інженер', 'Виконроб', '№ позиції', 'Найменування робіт', 'Од. виміру', 'Кількість', 'Ціна за од.', 'Сума'],
        ...requests.flatMap(r => worksOf(r).map((work, i) =>
          [r.id, r.team, r.person, i + 1, work.title, work.unit, work.quantity, work.price, lineAmount(work)])),
      ],
    },
    {
      name: 'Видано',
      rows: [
        ['№ заявки', 'Інженер', 'Виконроб', 'Об’єкт', 'Дата', 'Сума', 'Спосіб', 'Примітка'],
        ...requests.flatMap(r => r.payments.map(item =>
          [r.id, r.team, r.person, r.project, item.date, item.amount, item.method, item.note])),
      ],
    },
    {
      name: 'Відзвітовано',
      rows: [
        ['№ заявки', 'Інженер', 'Виконроб', 'Об’єкт', 'Дата', 'Сума', 'Статус', 'Коментар', 'Дата рішення', 'Примітка ВТВ', 'Документи'],
        ...requests.flatMap(r => r.reports.map(item => [
          r.id, r.team, r.person, r.project, item.date, item.amount, REPORT_STATES[item.state], item.note, item.review,
          item.comment, item.files.join(' | '),
        ])),
      ],
    },
    {
      name: 'Архів повернень',
      rows: [
        ['№ заявки', 'Інженер', 'Виконроб', 'Дата', 'Сума', 'Примітка'],
        ...requests.flatMap(r => r.refunds.map(item => [r.id, r.team, r.person, item.date, item.amount, item.note])),
      ],
    },
    {
      name: 'Чеки',
      rows: [
        ['№', 'Об’єкт', 'Виконроб', 'Вид', 'Сума', 'Фото'],
        ...requests.flatMap(r => (r.receipts ?? []).map(item =>
          [r.id, r.project, r.person, receiptLabel(r), item.amount, item.photo.name])),
      ],
    },
    {
      name: 'Облікова програма',
      rows: [
        ['№', 'Сума', 'Дата', 'Бухгалтер', 'Документ'],
        ...requests.flatMap(r => postingEntries(r).map(item =>
          [r.id, item.amount, item.posting?.date ?? 'Очікує', item.posting?.actor, item.posting?.reference])),
      ],
    },
    {
      name: 'Коригування',
      rows: [
        ['№', 'Дата', 'Причина', 'Деталі', 'Проведено'],
        ...requests.flatMap(r => (r.corrections ?? []).map(item =>
          [r.id, item.date, item.reason, item.detail, item.posting?.date ?? 'Очікує'])),
      ],
    },
    {
      name: 'Історія',
      rows: [
        ['№ заявки', 'Дата', 'Користувач', 'Роль', 'Дія'],
        ...requests.flatMap(r => r.history.map(item => [r.id, item.date, item.actor, item.role, item.action])),
      ],
    },
    { name: 'Виконроби', rows: [['ПІБ', 'Головний інженер'], ...directory.map(item => [item.name, item.engineer])] },
    { name: 'Об’єкти', rows: [['Назва об’єкта', 'Додав', 'Дата'], ...projects.map(item => [item.name, item.addedBy, item.date])] },
  ]
}

export const downloadExcel = (data: BackupData) => downloadBlob(createXlsx(backupSheets(data)), 'budkontrol-backup.xlsx')

export function downloadJson({ requests, directory, projects }: BackupData) {
  const data = {
    format: 'budkontrol-demo-backup',
    version: 1,
    createdAt: new Date().toISOString(),
    // team обчислює сайт, у даних сервера цього поля немає.
    requests: requests.map(({ team: _team, ...request }) => request),
    directory,
    projects,
  }
  downloadBlob(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }), 'budkontrol-backup.json')
}
