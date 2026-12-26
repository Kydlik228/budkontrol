import { useState } from 'react'
import { apiPost } from '../../api'
import PasswordField from '../../components/PasswordField'
import { useSubmit } from '../../hooks/useSubmit'
import type { LoginResult } from '../../types'
import LoginForm from '../LoginForm'

interface Props {
  ticket: string
  onDone: (result: LoginResult) => void
  onRestart: () => void
}

function NewPasswordStep({ ticket, onDone, onRestart }: Props) {
  const [password, setPassword] = useState('')
  const [repeat, setRepeat] = useState('')
  const form = useSubmit(async () => {
    if (password !== repeat) throw new Error('Паролі не збігаються.')
    onDone(await apiPost<LoginResult>('/login/password', { ticket, password }))
  })

  return (
    <LoginForm title="Новий пароль" button="Зберегти пароль" onRestart={onRestart} {...form}>
      <p>Замініть тимчасовий пароль на власний, від 10 символів.</p>
      <PasswordField
        label="Новий пароль"
        value={password}
        onChange={setPassword}
        autoComplete="new-password"
        minLength={10}
        autoFocus
      />
      <PasswordField label="Повторіть пароль" value={repeat} onChange={setRepeat} autoComplete="new-password" />
    </LoginForm>
  )
}

export default NewPasswordStep
