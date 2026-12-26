import { useState } from 'react'
import { apiPost } from '../api'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { useDialog } from '../dialog/DialogContext'
import { notify } from '../lib/notify'
import CodeField from './CodeField'

function DisableTwoFactorForm() {
  const { close } = useDialog()
  const [code, setCode] = useState('')

  const submit = async () => {
    await apiPost('/account/two-factor/disable', { code })
    close()
    notify('Код під час входу вимкнено')
  }

  return (
    <Dialog title="Вимкнути Google Authenticator">
      <ActionForm submit="Вимкнути" danger onSubmit={submit}>
        <CodeField label="Код із застосунку або резервний код" value={code} onChange={setCode} />
      </ActionForm>
    </Dialog>
  )
}

export default DisableTwoFactorForm
