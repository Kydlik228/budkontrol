import { useDialog } from '../dialog/DialogContext'
import { useOffice } from '../office/OfficeContext'
import { ROLE_LABELS } from '../roles'
import AccessForm from '../staff/AccessForm'
import type { Role } from '../types'

const selectClass = 'min-w-0 rounded-lg border-[1.5px] px-2.5 py-2 text-sm font-semibold max-md:flex-1'

const OWN_ROLE = 'own'

// Лише адміністратор відкриває інші кабінети: ВТВ з робочими даними та тестові ролі.
function RoleMenu() {
  const { user, role, staff, switchRole } = useOffice()
  const dialog = useDialog()
  const me = staff?.find(person => person.id === user.tg_id && !person.locked)

  if (!user.office_admin) return null

  const open = (next: string) => {
    if (next === OWN_ROLE && me) return dialog.open(<AccessForm person={me} />)
    if (user.tester) sessionStorage.setItem('bkPreviousTest', role)
    switchRole(next)
  }

  return (
    <>
      <select
        aria-label="Робоча роль"
        value={user.tester ? 'training' : role}
        onChange={event => open(event.target.value)}
        className={`${selectClass} border-[#399c86] bg-[#f0faf6] text-[#184f42]`}
      >
        {user.tester && <option value="training" disabled>Тест · {ROLE_LABELS[role]}</option>}
        {!user.tester && role !== 'administrator' && role !== 'pto' && <option value={role} disabled>{ROLE_LABELS[role]}</option>}
        <option value={user.tester ? 'officePto' : role === 'pto' ? 'pto' : 'officePto'}>ВТВ</option>
        <option value="administrator">Адміністратор</option>
        {me && <option value={OWN_ROLE}>Змінити мою роль…</option>}
      </select>
      {role === 'administrator' && !user.tester && (
        <select
          aria-label="Тестова роль"
          value=""
          onChange={event => open(event.target.value)}
          className={`${selectClass} border-[#c58d80] bg-[#fff8f5] text-[#90372b]`}
        >
          <option value="">Тестова роль</option>
          {(Object.keys(ROLE_LABELS) as Role[]).filter(value => value !== 'administrator').map(value => (
            <option key={value} value={value}>Тест · {ROLE_LABELS[value]}</option>
          ))}
        </select>
      )}
    </>
  )
}

export default RoleMenu
