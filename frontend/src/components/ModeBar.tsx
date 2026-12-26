import { useNavigate } from 'react-router-dom'
import { useOffice } from '../office/OfficeContext'
import { ROLE_LABELS } from '../roles'
import Button from './Button'

// Смуга, яка показує, чи це робочі дані, чи тестові, і перемикає між ними.
function ModeBar() {
  const { user, role, switchRole } = useOffice()
  const navigate = useNavigate()

  const visible = user.tester ? user.office_admin || !user.training_only : user.office_admin && role === 'administrator'
  if (!visible) return null

  const toggle = async () => {
    const previous = sessionStorage.getItem('bkPreviousTest') ?? 'foreman'
    if (user.tester) sessionStorage.setItem('bkPreviousTest', role)
    navigate('/')
    await switchRole(user.tester ? (user.office_admin ? 'administrator' : '') : previous).catch(() => {})
  }

  return (
    <div className={`flex flex-wrap items-center justify-between gap-2 border-b px-8 py-2 text-sm font-semibold max-md:px-3 ${user.tester ? 'border-[#fecaca] bg-[#fff1f2] text-[#991b1b]' : 'border-[#cfe0f5] bg-[#eff6ff] text-[#184682]'}`}>
      <span>{user.tester ? 'Тестові заявки' : `${ROLE_LABELS[role]} · Робочі дані`}</span>
      <Button size="sm" onClick={toggle}>{user.tester ? 'Повернутися до роботи' : 'До тестових заявок'}</Button>
    </div>
  )
}

export default ModeBar
