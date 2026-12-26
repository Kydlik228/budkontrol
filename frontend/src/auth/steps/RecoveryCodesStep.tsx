import LoginForm from '../LoginForm'
import RecoveryCodes from '../RecoveryCodes'

function RecoveryCodesStep({ codes, onDone }: { codes: string[]; onDone: () => void }) {
  return (
    <LoginForm
      title="Резервні коди"
      button="Я зберіг коди, увійти"
      onSubmit={event => {
        event.preventDefault()
        onDone()
      }}
    >
      <RecoveryCodes codes={codes} />
    </LoginForm>
  )
}

export default RecoveryCodesStep
