import { useState } from 'react'
import { apiPost } from '../api'
import TextField, { SelectField } from '../components/TextField'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { useDialog } from '../dialog/DialogContext'
import { ENGINEERS } from '../lib/teams'
import { useOffice } from '../office/OfficeContext'
import { ASSIGNABLE_ROLES } from './labels'
import LoginField from './LoginField'
import PasswordDialog from './PasswordDialog'
import type { IssuedLogin } from './PasswordDialog'

function NewStaffForm() {
  const { refresh } = useOffice()
  const dialog = useDialog()
  const [name, setName] = useState('')
  const [role, setRole] = useState('')
  const [engineer, setEngineer] = useState('')
  const [login, setLogin] = useState('')
  const [telegram, setTelegram] = useState('')

  const submit = async () => {
    const issued = await apiPost<IssuedLogin>('/staff', {
      name, role, engineer: role === 'foreman' ? engineer : '', login, tg_id: telegram ? Number(telegram) : null,
    })
    dialog.close()
    dialog.open(<PasswordDialog {...issued} />)
    refresh().catch(() => {})
  }

  return (
    <Dialog title="Новий працівник">
      <ActionForm submit="Створити" onSubmit={submit}>
        <TextField label="ПІБ" value={name} onChange={setName} required maxLength={100} />
        <SelectField label="Роль" value={role} onChange={setRole} options={ASSIGNABLE_ROLES} placeholder="Оберіть роль" />
        {role === 'foreman' && (
          <SelectField label="Головний інженер" value={engineer} onChange={setEngineer} options={ENGINEERS} placeholder="Оберіть інженера" />
        )}
        <LoginField value={login} onChange={setLogin} />
        <TextField label="Telegram ID (необов’язково)" value={telegram} onChange={setTelegram} inputMode="numeric" pattern="[0-9]{1,15}" />
        <p className="text-sm text-muted">Telegram ID потрібен для сповіщень і входу з Telegram. Додати його пізніше не можна.</p>
      </ActionForm>
    </Dialog>
  )
}

export default NewStaffForm
