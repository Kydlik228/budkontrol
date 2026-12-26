import { useState } from 'react'
import { Navigate } from 'react-router-dom'
import { useAuth } from '../auth/AuthContext'
import { saveDevice } from '../auth/device'
import CodeStep from '../auth/steps/CodeStep'
import CredentialsStep from '../auth/steps/CredentialsStep'
import NewPasswordStep from '../auth/steps/NewPasswordStep'
import RecoveryCodesStep from '../auth/steps/RecoveryCodesStep'
import TelegramStep from '../auth/steps/TelegramStep'
import Brand from '../components/Brand'
import { canLoginByTelegram } from '../telegram/miniApp'
import type { LoginResult } from '../types'

function LoginPage() {
  const { isLoggedIn, login } = useAuth()
  const [byTelegram, setByTelegram] = useState(canLoginByTelegram)
  const [account, setAccount] = useState('')
  // Остання відповідь сервера: вона визначає, який крок показати.
  const [result, setResult] = useState<LoginResult | null>(null)

  if (isLoggedIn) return <Navigate to="/" replace />

  const proceed = (next: LoginResult, loginName = account) => {
    setAccount(loginName)
    if (next.device) saveDevice(loginName, next.device)
    if (next.token && !next.recovery_codes) login(next.token)
    else setResult(next)
  }
  const restart = () => {
    setByTelegram(false)
    setResult(null)
  }

  const renderStep = () => {
    if (!result && byTelegram) return <TelegramStep onDone={proceed} onCancel={() => setByTelegram(false)} />
    if (!result) return <CredentialsStep onDone={proceed} />
    const { token, recovery_codes: codes, ticket = '' } = result
    if (token && codes) return <RecoveryCodesStep codes={codes} onDone={() => login(token)} />
    if (result.step === 'password') return <NewPasswordStep ticket={ticket} onDone={proceed} onRestart={restart} />
    return <CodeStep key={ticket} ticket={ticket} setup={result.setup} onDone={proceed} onRestart={restart} />
  }

  return (
    <main className="px-4 py-[8vh]">
      <div className="mx-auto flex max-w-[400px] flex-col gap-6 rounded-[20px] bg-white p-7 shadow-[0_12px_50px_#12284918]">
        <Brand />
        {renderStep()}
      </div>
    </main>
  )
}

export default LoginPage
