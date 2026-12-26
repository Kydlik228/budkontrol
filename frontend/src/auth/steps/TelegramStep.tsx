import { useEffect, useState } from 'react'
import { apiPost } from '../../api'
import Button from '../../components/Button'
import { initData, miniAppAccount } from '../../telegram/miniApp'
import type { LoginResult } from '../../types'
import { readDevice } from '../device'

interface Props {
  onDone: (result: LoginResult, account: string) => void
  onCancel: () => void
}

// У Mini App людину вже впізнав Telegram: логін і пароль не потрібні.
function TelegramStep({ onDone, onCancel }: Props) {
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    const account = miniAppAccount()
    apiPost<LoginResult>('/mini', { initData, device: readDevice(account) }).then(
      result => active && onDone(result, account),
      (err: Error) => active && setError(err.message),
    )
    return () => {
      active = false
    }
    // Входимо один раз, коли застосунок відкрився.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  if (!error) return <p role="status">Вхід через Telegram…</p>
  return (
    <div className="flex flex-col gap-4">
      <p role="alert" className="text-danger">{error}</p>
      <p>Закрийте застосунок і відкрийте його з бота ще раз.</p>
      <Button variant="link" onClick={onCancel}>Увійти за логіном і паролем</Button>
    </div>
  )
}

export default TelegramStep
