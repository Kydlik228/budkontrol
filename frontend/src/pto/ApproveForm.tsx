import { useState } from 'react'
import Notice from '../components/Notice'
import { AmountField, TextArea } from '../components/TextField'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { parseAmount } from '../lib/amount'
import { isReceipt } from '../lib/finance'
import { money } from '../lib/format'
import { countReceipts } from '../lib/plural'
import EditingNotice from '../requests/EditingNotice'
import ReceiptGallery from '../requests/ReceiptGallery'
import RequestSummary from '../requests/RequestSummary'
import { requestBody, useOperation } from '../requests/useOperation'
import type { Request } from '../types'
import WorkFlagsPicker from './WorkFlagsPicker'

function ApproveForm({ request: r }: { request: Request }) {
  const operate = useOperation()
  const receipt = isReceipt(r)
  const [amount, setAmount] = useState(String(r.amount))
  const [note, setNote] = useState('')
  const [flags, setFlags] = useState(r.workFlags ?? [])

  const submit = async () => operate(
    requestBody('approve', r, { amount: receipt ? r.amount : parseAmount(amount, r.amount), note, workFlags: flags }),
    { message: receipt ? 'Чеки погоджено. Передано до бухгалтерії для проведення.' : 'Заявку передано на оплату.' },
  )

  return (
    <Dialog title="Погодження заявки" wide>
      <ActionForm submit={receipt ? 'Погодити чеки' : 'Погодити'} onSubmit={submit} details={receipt && <ReceiptGallery request={r} />}>
        <EditingNotice kind="request" id={r.id} />
        <RequestSummary request={r} />
        {receipt ? (
          <Notice>
            Погодження: {countReceipts(r.receipts?.length ?? 0)} на <b>{money(r.amount)}</b>. Звіт буде створено
            автоматично та передано в бухгалтерію для проведення в обліковій програмі. Якщо суми не збігаються, поверніть
            заявку.
          </Notice>
        ) : (
          <AmountField label="Погоджена сума, грн" value={amount} onChange={setAmount} max={r.amount} />
        )}
        <TextArea label="Коментар ВТВ" value={note} onChange={setNote} />
        <WorkFlagsPicker request={r} flags={flags} onChange={setFlags} />
      </ActionForm>
    </Dialog>
  )
}

export default ApproveForm
