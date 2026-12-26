import { useState } from 'react'
import Notice from '../components/Notice'
import TextField from '../components/TextField'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { requestBody, useOperation } from '../requests/useOperation'
import type { Correction, Request } from '../types'

function CorrectionForm({ request, correction }: { request: Request; correction: Correction }) {
  const operate = useOperation()
  const [reference, setReference] = useState('')

  return (
    <Dialog title="Підтвердити коригування в обліковій програмі">
      <ActionForm
        submit="Підтвердити"
        onSubmit={() => operate(
          requestBody('correct1c', request, { correctionId: correction.id, reference }),
          { message: 'Коригування в обліковій програмі підтверджено.' },
        )}
      >
        <Notice>{correction.detail}</Notice>
        <p>{correction.reason}</p>
        <TextField label="Номер документа в обліковій програмі (необов’язково)" value={reference} onChange={setReference} maxLength={120} />
      </ActionForm>
    </Dialog>
  )
}

export default CorrectionForm
