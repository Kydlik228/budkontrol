import { useState } from 'react'
import Notice from '../components/Notice'
import TextField, { AmountField, TextArea } from '../components/TextField'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { requestNo } from '../lib/finance'
import EditingNotice from '../requests/EditingNotice'
import { requestBody, useOperation } from '../requests/useOperation'
import type { Report, Request } from '../types'

function EditReportForm({ request, report }: { request: Request; report: Report }) {
  const operate = useOperation()
  const [amount, setAmount] = useState(String(report.amount))
  const [date, setDate] = useState(report.date.slice(0, 10))
  const [note, setNote] = useState(report.note ?? '')
  const [reason, setReason] = useState('')

  return (
    <Dialog title={`Виправити розписку · №${requestNo(request)}`}>
      <ActionForm
        submit="Зберегти"
        onSubmit={() => operate(
          requestBody('editReport', request, { reportId: report.id, amount: Number(amount), date, note, reason }),
          { message: 'Розписку виправлено.' },
        )}
      >
        <EditingNotice kind="request" id={request.id} />
        <Notice>Попередні дані зберігаються. Якщо звіт погоджено, бухгалтерія отримає завдання на звірку.</Notice>
        <AmountField label="Сума розписки" value={amount} onChange={setAmount} />
        <TextField label="Дата розписки" type="date" value={date} onChange={setDate} />
        <TextArea label="Примітка" value={note} onChange={setNote} />
        <TextArea label="Причина виправлення" value={reason} onChange={setReason} required />
      </ActionForm>
    </Dialog>
  )
}

export default EditReportForm
