import { useState } from 'react'
import Fold from '../components/Fold'
import Notice from '../components/Notice'
import { AmountField, TextArea } from '../components/TextField'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import AttachmentsField from '../files/AttachmentsField'
import { useAttachments } from '../files/useAttachments'
import { parseAmount } from '../lib/amount'
import { available, due, paid, worksOf } from '../lib/finance'
import { money } from '../lib/format'
import EditingNotice from '../requests/EditingNotice'
import RequestSummary from '../requests/RequestSummary'
import { requestBody, useOperation } from '../requests/useOperation'
import WorkTable from '../requests/WorkTable'
import type { Request } from '../types'

function ReportForm({ request: r }: { request: Request }) {
  const operate = useOperation()
  const attachments = useAttachments()
  const max = available(r)
  const [amount, setAmount] = useState(String(max))
  const [note, setNote] = useState('')

  const submit = async () => operate(
    requestBody('report', r, { amount: parseAmount(amount, max), note }),
    { message: 'Звіт передано на перевірку.', files: attachments.getFiles() },
  )

  return (
    <Dialog title="Новий звіт по заявці">
      <ActionForm
        submit="Передати звіт у ВТВ"
        onSubmit={submit}
        details={<Fold title="Перелік робіт" count={`${worksOf(r).length} поз.`}><WorkTable request={r} /></Fold>}
      >
        <EditingNotice kind="request" id={r.id} />
        <RequestSummary request={r} />
        <Notice>
          <p>Доступно для звітування: <b>{money(max)}</b></p>
          <p>Отримав: {money(paid(r))}</p>
          {due(r) > 0 && <p>Звіт можна подати до оплати.</p>}
        </Notice>
        <AmountField label="Фактично витрачено, грн" value={amount} onChange={setAmount} max={max} />
        <TextArea label="Коментар (необов’язково)" value={note} onChange={setNote} />
        <AttachmentsField attachments={attachments} />
      </ActionForm>
    </Dialog>
  )
}

export default ReportForm
