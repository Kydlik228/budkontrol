import SecurityDialog from '../account/SecurityDialog'
import { useAuth } from '../auth/AuthContext'
import { useDialog } from '../dialog/DialogContext'
import { useOffice } from '../office/OfficeContext'
import Brand from './Brand'
import ContactsDialog from './ContactsDialog'
import NavMenu, { navButtonClass } from './NavMenu'

function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { synced, user, role, switchRole } = useOffice()
  const { logout } = useAuth()
  const dialog = useDialog()

  return (
    <>
      {open && <div className="fixed inset-0 z-10 bg-[#13253888] md:hidden" onClick={onClose} />}
      <aside
        className={`sticky top-0 flex h-dvh w-60 shrink-0 flex-col gap-8 overflow-y-auto bg-linear-to-b from-nav to-[#1d3b55] px-4 pt-[calc(1.5rem+env(safe-area-inset-top))] pb-[calc(1.5rem+env(safe-area-inset-bottom))] text-[#e9f1fb] transition-transform max-md:fixed max-md:left-0 max-md:z-20 ${open ? '' : 'max-md:invisible max-md:-translate-x-full'}`}
      >
        <div className="px-1.5"><Brand /></div>
        <NavMenu onSelect={onClose} />
        <div className="mt-auto flex flex-col gap-1">
          {user.office_admin && (user.tester || role !== 'administrator') && (
            <button type="button" className={navButtonClass} onClick={() => switchRole('administrator')}>Перейти до адміністратора</button>
          )}
          <button type="button" className={navButtonClass} onClick={() => dialog.open(<SecurityDialog />)}>Безпека входу</button>
          <button type="button" className={navButtonClass} onClick={() => dialog.open(<ContactsDialog />)}>
            Сповістити про проблему
          </button>
          <p className="px-2.5 py-2 text-xs text-[#a8b8c8]">{synced}</p>
          <button type="button" className={navButtonClass} onClick={logout}>Вийти</button>
        </div>
      </aside>
    </>
  )
}

export default Sidebar
