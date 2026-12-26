import { useState } from 'react'
import { apiPost } from '../../api'
import TextField from '../../components/TextField'
import { useSubmit } from '../../hooks/useSubmit'
import type { LoginResult, TwoFactorSetup } from '../../types'
import LoginForm from '../LoginForm'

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
      {setup ? <SetupGuide setup={setup} /> : <p>Введіть 6 цифр із Google Authenticator або резервний код.</p>}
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

function SetupGuide({ setup }: { setup: TwoFactorSetup }) {
  return (
    <>
      <p>
        Для вашої ролі потрібен другий крок входу. Відкрийте Google Authenticator, натисніть «+» і відскануйте QR-код.
      </p>
      {/* SVG створює наш сервер, даних від користувачів у ньому немає. */}
      <div
        role="img"
        aria-label="QR-код для Google Authenticator"
        className="mx-auto [&_svg]:size-[220px]"
        dangerouslySetInnerHTML={{ __html: setup.qr }}
      />
      <p className="text-center text-sm">
        Або введіть ключ вручну:
        <code className="mt-1 block text-base break-words select-all">{setup.secret.match(/.{1,4}/g)?.join(' ')}</code>
      </p>
    </>
  )
}

export default CodeStep
