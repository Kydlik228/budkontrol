import { useState } from 'react'
import { apiPost } from '../../api'
import PasswordField from '../../components/PasswordField'
import TextField from '../../components/TextField'
import { useSubmit } from '../../hooks/useSubmit'
import type { LoginResult } from '../../types'
import { readDevice } from '../device'
import LoginForm from '../LoginForm'

function CredentialsStep({ onDone }: { onDone: (result: LoginResult, login: string) => void }) {
  const [login, setLogin] = useState('')
  const [password, setPassword] = useState('')
  const form = useSubmit(async () => {
    onDone(await apiPost<LoginResult>('/login', { login, password, device: readDevice(login) }), login)
  })

  return (
    <LoginForm title="Вхід" button="Увійти" {...form}>
      <TextField
        label="Логін"
        value={login}
        onChange={setLogin}
        required
        autoFocus
        autoComplete="username"
        autoCapitalize="none"
        spellCheck={false}
        maxLength={64}
      />
      <PasswordField label="Пароль" value={password} onChange={setPassword} autoComplete="current-password" />
    </LoginForm>
  )
}

export default CredentialsStep
