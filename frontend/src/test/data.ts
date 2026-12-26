import type { Office, Report, Request, Role } from '../types'

export function makeRequest(fields: Partial<Request> = {}): Request {
  return {
    id: 1,
    version: 1,
    project: 'ЖК Сонячний',
    person: 'Іван Виконроб',
    team: 'Саша',
    own: true,
    title: 'Штукатурення',
    amount: 1000,
    approved: 0,
    stage: 'new',
    created: '2026-12-01',
    due: '2026-12-10',
    executor: 'Бригада 1',
    description: '',
    note: '',
    review: null,
    workItems: [{ title: 'Штукатурення', unit: 'м²', quantity: 10, price: 100 }],
    files: [],
    payments: [],
    reports: [],
    refunds: [],
    history: [{ date: '2026-12-01T10:00:00Z', actor: 'Іван Виконроб', role: 'Виконроб', action: 'Подано заявку' }],
    ...fields,
  }
}

export const makePayment = (amount: number) => ({ amount, date: '2026-12-02', method: 'Готівка', note: '' })

export function makeReport(fields: Partial<Report> = {}): Report {
  return { id: 'r1', amount: 100, date: '2026-12-03', note: '', state: 'accepted', review: null, comment: '', files: [], ...fields }
}

const photo = { key: 'a', name: 'chek.png' }

// По одній заявці на кожен важливий стан.
export const requests = [
  makeRequest({ id: 1 }),
  makeRequest({ id: 2, stage: 'approved', approved: 900, payments: [makePayment(300)] }),
  makeRequest({
    id: 3, stage: 'approved', approved: 500, payments: [makePayment(500)],
    reports: [makeReport({ amount: 200 }), makeReport({ id: 'r2', state: 'pending' })],
  }),
  makeRequest({
    id: 4, stage: 'approved', approved: 100, payments: [makePayment(100)],
    reports: [makeReport({ posting: { date: '2026-12-04', actor: 'Марія Бухгалтер' } })],
  }),
  makeRequest({
    id: 5, kind: 'receipt', receiptType: 'car', stage: 'approved', approved: 250, amount: 250, workItems: [],
    receipts: [{ amount: 250, photo }], attachments: [photo], files: [photo.name],
  }),
  makeRequest({ id: 6, stage: 'cancelled', cancelledByRole: 'foreman', restoreUntil: '2099-01-01T00:00:00Z' }),
]

export function makeOffice(role: Role): Office {
  return {
    user: { tg_id: 1, name: 'Тест Працівник', role, engineer: 'Саша', office_admin: role === 'administrator', tester: false, training_only: false },
    requests,
    projects: [{ name: 'ЖК Сонячний', engineer: 'Саша' }],
    directory: [{ name: 'Іван Виконроб', engineer: 'Саша' }],
    members: [],
    staff: role !== 'administrator' ? undefined : [{
      id: 2, name: 'Новий Працівник', role: 'pending', engineer: '', requested: 'foreman',
      admin: false, locked: false, login: '', two_factor: false, telegram: true,
    }],
    contacts: [],
  }
}
