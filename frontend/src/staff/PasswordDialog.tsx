import Button from '../components/Button'
import Dialog from '../dialog/Dialog'
import { useDialog } from '../dialog/DialogContext'

export interface IssuedLogin {
  login: string
  password: string
}

// Тимчасовий пароль, який адміністратор передає працівнику.
function PasswordDialog({ login, password }: IssuedLogin) {
  const { close } = useDialog()

  return (
    <Dialog title="Передайте працівнику">
      <p>Логін: <b className="select-all">{login}</b></p>
      <p>Тимчасовий пароль: <code className="ml-1 rounded-md bg-page px-2.5 py-1.5 text-lg select-all">{password}</code></p>
      <p className="text-sm text-muted">Пароль показано лише зараз. Під час першого входу працівник замінить його на власний.</p>
      <Button variant="primary" className="self-end" onClick={close}>Готово</Button>
    </Dialog>
  )
}

export default PasswordDialog
