import { useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { DialogProvider } from '../dialog/DialogProvider'
import { notify } from '../lib/notify'
import { NAV_ITEMS, navTitle } from '../office/navigation'
import { useOffice } from '../office/OfficeContext'
import { ROLE_LABELS } from '../roles'
import ModeBar from './ModeBar'
import RoleMenu from './RoleMenu'
import Sidebar from './Sidebar'

function Layout() {
  const office = useOffice()
  const { user, role, refresh } = office
  const { pathname } = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)
  const current = NAV_ITEMS.find(item => item.path === pathname)

  const update = () => refresh().then(() => notify('Дані оновлено.')).catch((error: Error) => notify(error.message))

  return (
    <div className={`flex min-h-dvh ${user.tester ? 'training' : ''}`}>
      <DialogProvider>
        <Sidebar open={menuOpen} onClose={() => setMenuOpen(false)} />
        <div className="flex min-w-0 flex-1 flex-col">
          {/* env(): шапка не заходить під панель телефона чи Telegram. */}
          <header className="flex min-h-[72px] items-center justify-between gap-4 border-b border-line bg-white px-8 pt-[calc(0.5rem+env(safe-area-inset-top))] pb-2 max-md:min-h-16 max-md:px-3">
            <button type="button" aria-label="Меню" onClick={() => setMenuOpen(true)} className="size-11 text-2xl text-[#24374a] md:hidden">
              ☰
            </button>
            <p className="text-sm text-muted max-md:hidden">
              Робочий простір <span className="mx-2 text-[#a6b0bd]">/</span>
              <b className="text-[#26354a]">{current && navTitle(current, office)}</b>
            </p>
            <div className="flex min-w-0 items-center justify-end gap-3 max-md:flex-1">
              <span className="text-[13px] max-xl:hidden">{user.name} · {ROLE_LABELS[role]}</span>
              <RoleMenu />
              <div aria-hidden="true" className="grid size-9 shrink-0 place-items-center rounded-full bg-[#e2f1ee] font-bold text-[#176d5b] max-md:hidden">
                {ROLE_LABELS[role][0]}
              </div>
            </div>
          </header>
          <ModeBar />
          <main className="mx-auto w-full max-w-[1500px] flex-1 px-8 pt-7 pb-3 max-md:px-3 max-md:pt-4">
            <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#f1ddb0] bg-[#fff7e6] px-4 py-3 text-sm text-[#75521e]">
              <span>
                <b>{user.name} · {ROLE_LABELS[role]}</b> · {user.tester ? 'Тестовий реєстр' : 'Робочий реєстр'}
              </span>
              <button type="button" onClick={update} className="underline">Оновити дані</button>
            </div>
            <Outlet />
          </main>
          <footer className="px-8 pt-5 pb-[calc(1.25rem+env(safe-area-inset-bottom))] text-xs text-[#5f6e82] max-md:px-3">БудКонтроль · Спільний реєстр Telegram та сайту</footer>
        </div>
      </DialogProvider>
    </div>
  )
}

export default Layout
