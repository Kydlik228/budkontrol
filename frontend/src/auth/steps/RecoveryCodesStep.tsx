import LoginForm from '../LoginForm'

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
      <p>
        Збережіть резервні коди. Вони допоможуть увійти, якщо телефон загубиться. Кожен діє один раз, і більше ми їх не
        покажемо.
      </p>
      <pre className="rounded-[10px] bg-page p-4 text-center select-all">{codes.join('\n')}</pre>
    </LoginForm>
  )
}

export default RecoveryCodesStep
