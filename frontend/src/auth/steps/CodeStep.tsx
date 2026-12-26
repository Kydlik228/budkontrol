import { useState } from 'react'
import { apiPost } from '../../api'
import TextField from '../../components/TextField'
import { useSubmit } from '../../hooks/useSubmit'
import type { LoginResult, TwoFactorSetup } from '../../types'
import LoginForm from '../LoginForm'
import SetupGuide from '../SetupGuide'

interface Props {
  ticket: string
  setup?: TwoFactorSetup // є лише під час першого підключення
  onDone: (result: LoginResult) => void
  onRestart: () => void
}

// Код із Google Authenticator: звичайний вхід або перше підключення застосунку.
function CodeStep({ ticket, setup, onDone, onRestart }: Props) {
  const [code, setCode] = useState('')
  const [remember, setRemember] = useState(false)
  const form = useSubmit(async () => {
    onDone(await apiPost<LoginResult>(setup ? '/login/setup' : '/login/code', { ticket, code, remember }))
  })

  return (
    <LoginForm
      title={setup ? 'Захист входу' : 'Підтвердження входу'}
      button={setup ? 'Увімкнути' : 'Підтвердити'}
      onRestart={onRestart}
      {...form}
    >
      {setup
        ? <><p>Для вашої ролі потрібен другий крок входу.</p><SetupGuide setup={setup} /></>
        : <p>Введіть 6 цифр із Google Authenticator або резервний код.</p>}
      <TextField
        label="Код із застосунку"
        value={code}
        onChange={setCode}
        required
        autoFocus
        inputMode={setup ? 'numeric' : 'text'}
        autoComplete="one-time-code"
        maxLength={20}
      />
      <label className="flex items-center gap-2">
        <input
          type="checkbox"
          checked={remember}
          onChange={event => setRemember(event.target.checked)}
          className="size-4 accent-brand"
        />
        Запам’ятати цей пристрій на 30 днів
      </label>
    </LoginForm>
  )
}

export default CodeStep
