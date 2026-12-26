import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import App from './App'
import { saveToken } from './api'
import { NAV_ITEMS } from './office/navigation'
import { ROLE_LABELS } from './roles'
import { makeOffice } from './test/data'
import type { Office, Role } from './types'

// Замість сервера відповідає сам тест. Повертає тіла надісланих операцій.
function startApp(role: Role | null, path = '/', office: Partial<Office> = {}) {
  const operations: Record<string, unknown>[] = []
  vi.stubGlobal('fetch', async (url: string, options: RequestInit) => {
    if (url === '/api/office' && role) return Response.json({ ...makeOffice(role), ...office })
    if (url === '/api/operation') operations.push(JSON.parse(String(options.body)))
    return Response.json({})
  })
  if (role) saveToken('test')
  history.replaceState(null, '', path)
  render(<App />)
  return operations
}

const openPage = async (path: string) => {
  const nav = await screen.findByRole('navigation')
  const link = nav.querySelector(`a[href="${path}"]`)
  if (!link) throw new Error(`Немає пункту меню ${path}`)
  fireEvent.click(link)
}

test.each(Object.keys(ROLE_LABELS) as Role[])('%s відкриває всі сторінки свого меню', async role => {
  startApp(role)
  const nav = await screen.findByRole('navigation')
  const paths = [...nav.querySelectorAll('a')].map(link => link.getAttribute('href'))
  expect(paths).toEqual(NAV_ITEMS.filter(item => item.allowed(role)).map(item => item.path))

  for (const path of paths) {
    await openPage(path!)
    expect(location.pathname).toBe(path)
    expect(within(screen.getByRole('main')).getAllByRole('heading').length).toBeGreaterThan(0)
  }
})

test('порожній тестовий реєстр пояснює, що спершу потрібен об’єкт', async () => {
  startApp('foreman', '/', { projects: [], user: { ...makeOffice('foreman').user, tester: true } })
  fireEvent.click(await screen.findByRole('button', { name: /Подати заявку/ }))
  expect(await screen.findByText(/додайте об’єкт у ролі «Тест · ВТВ»/)).toBeTruthy()
})

test('чужу сторінку не можна відкрити за адресою', async () => {
  startApp('foreman', '/staff')
  await screen.findByRole('navigation')
  expect(location.pathname).toBe('/')
})

test('без входу будь-яка адреса, зокрема /webapp/, веде на форму входу', async () => {
  startApp(null, '/webapp/')
  expect(await screen.findByLabelText('Логін')).toBeTruthy()
  expect(location.pathname).toBe('/login')
})

test('бухгалтер платить частину або весь залишок', async () => {
  const operations = startApp('accountant')
  await openPage('/payments')
  const row = () => screen.getByLabelText('Видано за заявкою 2').closest('tr')!

  fireEvent.change(screen.getByLabelText('Видано за заявкою 2'), { target: { value: '1' } })
  fireEvent.click(within(row()).getByRole('button', { name: 'Записати' }))
  await waitFor(() => expect(operations[0]).toMatchObject({ action: 'pay', id: 2, version: 1, amount: 1 }))

  await waitFor(() => expect(screen.getByLabelText<HTMLInputElement>('Видано за заявкою 2').value).toBe(''))
  const current = row()
  fireEvent.click(within(current).getByRole('checkbox'))
  expect(screen.queryByLabelText('Видано за заявкою 2')).toBeNull()
  fireEvent.click(within(current).getByRole('button', { name: 'Записати' }))
  await waitFor(() => expect(operations[1]).toMatchObject({ action: 'pay', id: 2, amount: 600 }))
})

test('закриття фото лишає картку заявки відкритою', async () => {
  startApp('pto')
  await openPage('/requests')
  fireEvent.click(screen.getAllByRole('button', { name: '№2' })[0])
  const card = document.querySelector('dialog')!
  const inner = document.createElement('dialog')
  card.append(inner)
  fireEvent(inner, new Event('close', { bubbles: true }))
  expect(document.contains(card)).toBe(true)
  fireEvent(card, new Event('close'))
  await waitFor(() => expect(document.contains(card)).toBe(false))
})
