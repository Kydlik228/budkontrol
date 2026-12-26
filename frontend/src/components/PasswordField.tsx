import { useState } from 'react'
import TextField from './TextField'

interface Props {
  label: string
  value: string
  onChange: (value: string) => void
  autoComplete: 'current-password' | 'new-password'
  minLength?: number
  autoFocus?: boolean
}

function PasswordField(props: Props) {
  const [visible, setVisible] = useState(false)

  return (
    <TextField
      {...props}
      required
      maxLength={128}
      type={visible ? 'text' : 'password'}
      action={
        <button
          type="button"
          aria-label={visible ? 'Сховати пароль' : 'Показати пароль'}
          onClick={() => setVisible(!visible)}
          className="rounded-lg px-2 py-1 text-sm text-muted hover:text-ink"
        >
          {visible ? 'Сховати' : 'Показати'}
        </button>
      }
    />
  )
}

export default PasswordField
