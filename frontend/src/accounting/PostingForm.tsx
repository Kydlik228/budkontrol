import { useState } from 'react'
import TextField from '../components/TextField'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { money } from '../lib/format'
import RequestSummary from '../requests/RequestSummary'
import { requestBody, useOperation } from '../requests/useOperation'
import type { Report, Request } from '../types'

function PostingForm({ request, report }: { request: Request; report: Report }) {
  const operate = useOperation()
  const [reference, setReference] = useState('')

  return (
    <Dialog title="Підтвердити проведення в обліковій програмі">
      <ActionForm
        submit="Підтвердити проведення"
        onSubmit={() => operate(
          requestBody('post1c', request, { reportId: report.id, reference: reference.trim() }),
          { message: 'Проведення в обліковій програмі підтверджено.' },
        )}
      >
        <RequestSummary request={request} />
        <p>Сума: <b>{money(report.amount)}</b>. Підтверджуйте лише після фактичного проведення в обліковій програмі.</p>
        <TextField
          label="Номер документа в обліковій програмі"
          value={reference}
          onChange={setReference}
          required
          maxLength={120}
          pattern=".*\S.*"
          placeholder="Якщо номера немає, введіть «нема»"
          title="Введіть номер документа в обліковій програмі або «нема»"
        />
      </ActionForm>
    </Dialog>
  )
}

export default PostingForm
