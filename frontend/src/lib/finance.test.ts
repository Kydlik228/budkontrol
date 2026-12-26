import { expect, test } from 'vitest'
import { makePayment, makeReport, makeRequest } from '../test/data'
import { parseAmount } from './amount'
import { toCsv } from './csv'
import { available, due, lineAmount, outstanding, refundable, statusOf } from './finance'
import type { Status } from './finance'

const approved = (fields = {}) => makeRequest({ stage: 'approved', approved: 900, ...fields })

test('після часткової оплати рахує залишок від погодженої суми, а не від поданої', () => {
  const request = approved({ amount: 1000, payments: [makePayment(300)] })
  expect(due(request)).toBe(600)
  expect(outstanding(request)).toBe(300)
  expect(refundable(request)).toBe(300)
})

test('звіт на перевірці зменшує суму, на яку ще можна відзвітувати', () => {
  const request = approved({
    payments: [makePayment(900)],
    reports: [makeReport({ amount: 200 }), makeReport({ amount: 50, state: 'pending' }), makeReport({ amount: 70, state: 'rejected' })],
  })
  expect(available(request)).toBe(650)
  expect(outstanding(request)).toBe(700)
})

test('копійки не губляться під час додавання', () => {
  expect(due(approved({ approved: 0.3, payments: [makePayment(0.1), makePayment(0.2)] }))).toBe(0)
  expect(lineAmount({ quantity: 3, price: 0.1 })).toBe(0.3)
})

test.each<[Status, Parameters<typeof makeRequest>[0]]>([
  ['new', {}],
  ['returned', { stage: 'returned' }],
  ['cancelled', { stage: 'cancelled' }],
  ['approved', { stage: 'approved', approved: 900 }],
  ['partial', { stage: 'approved', approved: 900, payments: [makePayment(1)] }],
  ['paid', { stage: 'approved', approved: 900, payments: [makePayment(900)] }],
  ['reconcile', { stage: 'approved', approved: 900, payments: [makePayment(901)] }],
  ['report', { stage: 'approved', approved: 900, payments: [makePayment(900)], reports: [makeReport({ state: 'pending' })] }],
  ['balance', { stage: 'approved', approved: 900, payments: [makePayment(900)], reports: [makeReport()] }],
  ['posting', { stage: 'approved', approved: 100, payments: [makePayment(100)], reports: [makeReport()] }],
  ['closed', { stage: 'approved', approved: 100, payments: [makePayment(100)], reports: [makeReport({ posting: { date: '', actor: '' } })] }],
])('статус %s', (status, fields) => {
  expect(statusOf(makeRequest(fields))).toBe(status)
})

test('сума не може бути нульовою чи більшою за залишок', () => {
  expect(parseAmount('12.345', 100)).toBe(12.35)
  for (const value of ['', '0', '-1', '100.01', 'abc']) expect(() => parseAmount(value, 100)).toThrow()
})

test('CSV не дає Excel виконати текст як формулу', () => {
  expect(toCsv([['=1+1', 'Лапки "тут"', null]])).toBe('\ufeff"\'=1+1";"Лапки ""тут""";""')
})
