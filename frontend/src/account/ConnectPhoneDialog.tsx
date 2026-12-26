import { useState } from 'react'
import { apiPost, saveToken } from '../api'
import RecoveryCodes from '../auth/RecoveryCodes'
import SetupGuide from '../auth/SetupGuide'
import Button from '../components/Button'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { useDialog } from '../dialog/DialogContext'
import type { TwoFactorSetup } from '../types'
import CodeField from './CodeField'

// Три кроки: підтвердити, що це ви, відсканувати QR-код, зберегти резервні коди.
function ConnectPhoneDialog({ replacing }: { replacing: boolean }) {
  const { close } = useDialog()
  const [code, setCode] = useState('')
  const [setup, setSetup] = useState<TwoFactorSetup | null>(null)
  const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null)

  const start = async () => {
    const result = await apiPost<{ setup: TwoFactorSetup }>('/account/two-factor/setup', { code })
    setCode('')
    setSetup(result.setup)
  }
  const enable = async () => {
    const result = await apiPost<{ token: string; recovery_codes: string[] }>('/account/two-factor/enable', { code })
    saveToken(result.token)
    setRecoveryCodes(result.recovery_codes)
  }

  if (recoveryCodes) {
    return (
      <Dialog title="Резервні коди">
        <RecoveryCodes codes={recoveryCodes} />
        <Button variant="primary" className="self-end" onClick={close}>Я зберіг коди</Button>
      </Dialog>
    )
  }
  if (setup) {
    return (
      <Dialog title="Підключення Google Authenticator">
        <ActionForm key="enable" submit="Увімкнути" onSubmit={enable}>
          <SetupGuide setup={setup} />
          <CodeField value={code} onChange={setCode} />
        </ActionForm>
      </Dialog>
    )
  }
  return (
    <Dialog title={replacing ? 'Підключити інший телефон' : 'Увімкнути Google Authenticator'}>
      <ActionForm key="start" submit="Далі" onSubmit={start}>
        {replacing ? (
          <>
            <p>Підтвердьте, що це ви.</p>
            <CodeField label="Код зі старого телефона або резервний код" value={code} onChange={setCode} />
          </>
        ) : <p>Встановіть на телефон застосунок Google Authenticator. На наступному кроці з’явиться QR-код для нього.</p>}
      </ActionForm>
    </Dialog>
  )
}

export default ConnectPhoneDialog
