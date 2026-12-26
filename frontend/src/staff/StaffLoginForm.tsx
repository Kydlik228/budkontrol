import { useState } from 'react'
import { apiPost } from '../api'
import Button from '../components/Button'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { useDialog } from '../dialog/DialogContext'
import { notify } from '../lib/notify'
import { useOffice } from '../office/OfficeContext'
import type { StaffPerson } from '../types'
import LoginField from './LoginField'
import PasswordDialog from './PasswordDialog'
import type { IssuedLogin } from './PasswordDialog'

function StaffLoginForm({ person }: { person: StaffPerson }) {
  const { refresh } = useOffice()
  const dialog = useDialog()
  const [login, setLogin] = useState(person.login)

  const submit = async () => {
    const issued = await apiPost<IssuedLogin>(`/staff/${person.id}/login`, { login })
    dialog.close()
    dialog.open(<PasswordDialog {...issued} />)
    refresh().catch(() => {})
  }
  const resetTwoFactor = async () => {
    if (!confirm(`Скинути Google Authenticator для ${person.name}?`)) return
    try {
      await apiPost(`/staff/${person.id}/two-factor/reset`, {})
      dialog.close()
      notify('Скинуто. Працівник підключить новий телефон.')
      refresh().catch(() => {})
    } catch (error) {
      notify(error instanceof Error ? error.message : 'Не вдалося скинути')
    }
  }

  return (
    <Dialog title="Логін і пароль">
      <ActionForm submit={person.login ? 'Скинути пароль' : 'Видати пароль'} onSubmit={submit}>
        <p><b>{person.name}</b></p>
        <LoginField value={login} onChange={setLogin} />
        <p className="text-sm text-muted">Буде створено новий тимчасовий пароль. Працівнику доведеться увійти ще раз.</p>
        {person.two_factor && (
          <div className="flex flex-col items-start gap-1 rounded-lg border border-line p-3">
            <Button size="sm" onClick={resetTwoFactor}>Скинути Google Authenticator</Button>
            <span className="text-[13px] text-muted">Якщо працівник втратив телефон.</span>
          </div>
        )}
      </ActionForm>
    </Dialog>
  )
}

export default StaffLoginForm
