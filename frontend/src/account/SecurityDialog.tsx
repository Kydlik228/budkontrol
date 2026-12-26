import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { apiGet } from '../api'
import Button from '../components/Button'
import Dialog from '../dialog/Dialog'
import { useDialog } from '../dialog/DialogContext'
import type { AccountSecurity } from '../types'
import ConnectPhoneDialog from './ConnectPhoneDialog'
import DisableTwoFactorForm from './DisableTwoFactorForm'
import PasswordForm from './PasswordForm'

// Пароль і другий крок входу поточного працівника.
function SecurityDialog() {
  const { close, open } = useDialog()
  const [info, setInfo] = useState<AccountSecurity | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    apiGet<AccountSecurity>('/account/security').then(setInfo, (err: Error) => setError(err.message))
  }, [])

  // Далі працює інше вікно: після зміни дані тут уже застарілі.
  const go = (content: ReactNode) => {
    close()
    open(content)
  }

  return (
    <Dialog title="Безпека входу">
      {!info && <p role="status">{error || 'Завантаження…'}</p>}
      {info && (
        <>
          <section className="flex flex-col items-start gap-2 rounded-lg border border-line p-4">
            <h3 className="font-bold">Пароль</h3>
            {info.login ? (
              <>
                <p>Логін: <b>{info.login}</b></p>
                <Button onClick={() => go(<PasswordForm login={info.login} />)}>Змінити пароль</Button>
              </>
            ) : <p>Логін для сайту видає адміністратор.</p>}
          </section>
          <section className="flex flex-col items-start gap-2 rounded-lg border border-line p-4">
            <h3 className="font-bold">Google Authenticator</h3>
            <p>
              {info.two_factor
                ? 'Увімкнено: під час входу потрібен код із телефона.'
                : 'Вимкнено. Код із телефона захистить акаунт, навіть якщо хтось дізнається пароль.'}
            </p>
            <div className="flex flex-wrap gap-2">
              <Button onClick={() => go(<ConnectPhoneDialog replacing={info.two_factor} />)}>
                {info.two_factor ? 'Підключити інший телефон' : 'Увімкнути'}
              </Button>
              {info.two_factor && !info.two_factor_required && (
                <Button variant="danger" onClick={() => go(<DisableTwoFactorForm />)}>Вимкнути</Button>
              )}
            </div>
          </section>
        </>
      )}
    </Dialog>
  )
}

export default SecurityDialog
