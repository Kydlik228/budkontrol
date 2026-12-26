import { useState } from 'react'
import { apiPost } from '../api'
import TextField, { SelectField } from '../components/TextField'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { useDialog } from '../dialog/DialogContext'
import { notify } from '../lib/notify'
import { ENGINEERS } from '../lib/teams'
import { useOffice } from '../office/OfficeContext'
import type { StaffPerson } from '../types'
import { ASSIGNABLE_ROLES, staffRoleLabel } from './labels'

const KEEP = { value: 'keep', label: 'Залишити поточну роль' }
const BLOCK = { value: 'blocked', label: 'Заблокувати доступ' }

// Ім'я, роль і команда працівника. Адміністратор так само змінює і власну робочу роль.
function AccessForm({ person }: { person: StaffPerson }) {
  const { user, refresh, switchRole } = useOffice()
  const dialog = useDialog()
  const own = person.id === user.tg_id
  const [name, setName] = useState(person.name)
  const [role, setRole] = useState(KEEP.value)
  const [engineer, setEngineer] = useState(person.engineer)

  const submit = async () => {
    const newName = name.trim().replace(/\s+/g, ' ')
    if (!newName) throw new Error('Введіть ПІБ працівника.')
    if (role === KEEP.value && newName === person.name) throw new Error('Змініть ПІБ або виберіть роль.')
    await apiPost('/action', {
      action: 'staff',
      id: person.id,
      oldName: person.name,
      newName,
      oldRole: person.role,
      oldEngineer: person.engineer,
      newRole: role,
      engineer: role === 'foreman' ? engineer : '',
    })
    dialog.close()
    notify('Зміни збережено.')
    if (own && role !== KEEP.value) {
      await switchRole('')
    } else {
      await refresh().catch(() => {})
    }
  }

  return (
    <Dialog title={own ? 'Моя робоча роль' : 'Змінити доступ'}>
      <ActionForm submit={role === BLOCK.value ? 'Заблокувати' : 'Застосувати'} danger={role === BLOCK.value} onSubmit={submit}>
        <p className="text-sm text-muted">
          {person.telegram ? `Telegram ID ${person.id}` : 'Без Telegram'} · Зараз: <b className="text-ink">{staffRoleLabel(person.role)}</b>
        </p>
        <TextField label="ПІБ працівника" value={name} onChange={setName} required maxLength={100} />
        <SelectField label="Робоча роль" value={role} onChange={setRole} options={[KEEP, ...ASSIGNABLE_ROLES, ...(own ? [] : [BLOCK])]} />
        {role === 'foreman' && (
          <SelectField label="Головний інженер" value={engineer} onChange={setEngineer} options={ENGINEERS} placeholder="Оберіть інженера" />
        )}
        <p className="text-sm text-muted">
          {own
            ? 'Після зміни ролі відкриється вибраний кабінет. Повернутися можна кнопкою «Перейти до адміністратора».'
            : 'Повторний вхід потрібен лише після зміни ролі чи команди.'}
        </p>
      </ActionForm>
    </Dialog>
  )
}

export default AccessForm
