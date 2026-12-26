import { useState } from 'react'
import TextField, { AmountField, TextArea } from '../components/TextField'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { parseAmount } from '../lib/amount'
import { refundable } from '../lib/finance'
import { today } from '../lib/format'
import EditingNotice from '../requests/EditingNotice'
import RequestSummary from '../requests/RequestSummary'
import { requestBody, useOperation } from '../requests/useOperation'
import type { Request } from '../types'

// Виконроб повернув невитрачені гроші.
function RefundForm({ request: r }: { request: Request }) {
  const operate = useOperation()
  const max = refundable(r)
  const [amount, setAmount] = useState(String(max))
  const [date, setDate] = useState(today())
  const [note, setNote] = useState('')

  return (
    <Dialog title="Повернення залишку">
      <ActionForm
        submit="Зафіксувати повернення"
        onSubmit={async () => operate(
          requestBody('refund', r, { amount: parseAmount(amount, max), date, note }),
          { message: 'Повернення зафіксовано.' },
        )}
      >
        <EditingNotice kind="request" id={r.id} />
        <RequestSummary request={r} />
        <AmountField label="Сума повернених коштів, грн" value={amount} onChange={setAmount} max={max} />
        <TextField label="Дата повернення" type="date" value={date} onChange={setDate} max={today()} required />
        <TextArea label="Підстава" value={note} onChange={setNote} required />
      </ActionForm>
    </Dialog>
  )
}

export default RefundForm
