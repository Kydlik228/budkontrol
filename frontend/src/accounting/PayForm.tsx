import { useState } from 'react'
import Notice from '../components/Notice'
import TextField, { AmountField, SelectField, TextArea } from '../components/TextField'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { parseAmount } from '../lib/amount'
import { due } from '../lib/finance'
import { money, today } from '../lib/format'
import EditingNotice from '../requests/EditingNotice'
import RequestSummary from '../requests/RequestSummary'
import { requestBody, useOperation } from '../requests/useOperation'
import type { Request } from '../types'
import FullAmountCheck from './FullAmountCheck'

const METHODS = ['Безготівково', 'Готівка']

function PayForm({ request: r }: { request: Request }) {
  const operate = useOperation()
  const max = due(r)
  const [full, setFull] = useState(false)
  const [amount, setAmount] = useState('')
  const [date, setDate] = useState(today())
  const [method, setMethod] = useState(METHODS[0])
  const [note, setNote] = useState('')

  const submit = async () => operate(
    requestBody('pay', r, { amount: full ? max : parseAmount(amount, max), date, method, note }),
    { message: 'Оплату зафіксовано.' },
  )

  return (
    <Dialog title="Фіксація оплати">
      <ActionForm submit="Зберегти оплату" onSubmit={submit}>
        <EditingNotice kind="request" id={r.id} />
        <RequestSummary request={r} />
        <Notice>Залишок до оплати: <b>{money(max)}</b></Notice>
        <FullAmountCheck checked={full} onChange={setFull} />
        {!full && <AmountField label="Фактична сума оплати, грн" value={amount} onChange={setAmount} max={max} />}
        <TextField label="Дата оплати" type="date" value={date} onChange={setDate} max={today()} required />
        <SelectField label="Спосіб оплати" value={method} onChange={setMethod} options={METHODS} />
        <TextArea label="Коментар / номер документа" value={note} onChange={setNote} />
      </ActionForm>
    </Dialog>
  )
}

export default PayForm
