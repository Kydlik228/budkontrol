import { useState } from 'react'
import { apiPost, saveToken } from '../api'
import PasswordField from '../components/PasswordField'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { useDialog } from '../dialog/DialogContext'
import { notify } from '../lib/notify'

function PasswordForm({ login }: { login: string }) {
  const { close } = useDialog()
  const [current, setCurrent] = useState('')
  const [password, setPassword] = useState('')
  const [repeat, setRepeat] = useState('')

  const submit = async () => {
    if (password !== repeat) throw new Error('Паролі не збігаються.')
    // Старі сеанси закрито, тож сервер видає новий токен.
    const { token } = await apiPost<{ token: string }>('/account/password', { current, password })
    saveToken(token)
    close()
    notify('Пароль змінено')
  }

  return (
    <Dialog title="Змінити пароль">
      <ActionForm submit="Зберегти" onSubmit={submit}>
        {/* Щоб менеджер паролів оновив запис саме цього логіна. */}
        <input type="text" autoComplete="username" value={login} readOnly hidden />
        <PasswordField label="Поточний пароль" value={current} onChange={setCurrent} autoComplete="current-password" />
        <PasswordField label="Новий пароль, від 10 символів" value={password} onChange={setPassword} autoComplete="new-password" minLength={10} />
        <PasswordField label="Повторіть новий пароль" value={repeat} onChange={setRepeat} autoComplete="new-password" />
        <p className="text-sm text-muted">На інших пристроях доведеться увійти ще раз.</p>
      </ActionForm>
    </Dialog>
  )
}

export default PasswordForm
