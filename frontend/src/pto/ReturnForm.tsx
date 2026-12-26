import { useState } from 'react'
import { TextArea } from '../components/TextField'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { isReceipt } from '../lib/finance'
import EditingNotice from '../requests/EditingNotice'
import ReceiptGallery from '../requests/ReceiptGallery'
import RequestSummary from '../requests/RequestSummary'
import { requestBody, useOperation } from '../requests/useOperation'
import type { Request } from '../types'
import WorkFlagsPicker from './WorkFlagsPicker'

function ReturnForm({ request: r }: { request: Request }) {
  const operate = useOperation()
  const [note, setNote] = useState('')
  const [flags, setFlags] = useState(r.workFlags ?? [])

  return (
    <Dialog title="❗ Повернення заявки" wide>
      <ActionForm
        danger
        submit="Повернути виконробу"
        onSubmit={() => operate(requestBody('return', r, { note, workFlags: flags }), { message: 'Заявку повернуто виконробу.' })}
        details={isReceipt(r) && <ReceiptGallery request={r} />}
      >
        <EditingNotice kind="request" id={r.id} />
        <RequestSummary request={r} />
        <TextArea label="Що потрібно виправити?" value={note} onChange={setNote} required />
        <WorkFlagsPicker request={r} flags={flags} onChange={setFlags} />
      </ActionForm>
    </Dialog>
  )
}

export default ReturnForm
