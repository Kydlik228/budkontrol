import { useState } from 'react'
import Notice from '../components/Notice'
import { TextArea } from '../components/TextField'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { money } from '../lib/format'
import ReportDocuments from '../reports/ReportDocuments'
import EditingNotice from '../requests/EditingNotice'
import RequestSummary from '../requests/RequestSummary'
import { requestBody, useOperation } from '../requests/useOperation'
import type { Report, Request } from '../types'

interface Props {
  request: Request
  report: Report
  accept: boolean
}

// Рішення ВТВ за звітом: погодити або повернути виконробу.
function ReviewReportForm({ request, report, accept }: Props) {
  const operate = useOperation()
  const [note, setNote] = useState('')

  return (
    <Dialog title={accept ? 'Погодження звіту' : 'Повернення звіту'}>
      <ActionForm
        danger={!accept}
        submit={accept ? 'Погодити звіт' : 'Повернути звіт'}
        onSubmit={() => operate(
          requestBody(accept ? 'acceptReport' : 'rejectReport', request, { reportId: report.id, note }),
          { message: accept ? 'Звіт погоджено.' : 'Звіт повернуто.' },
        )}
        details={<ReportDocuments request={request} report={report} />}
      >
        <EditingNotice kind="request" id={request.id} />
        <RequestSummary request={request} />
        <Notice>Сума звіту: <b>{money(report.amount)}</b></Notice>
        <TextArea label="Коментар ВТВ" value={note} onChange={setNote} required={!accept} />
      </ActionForm>
    </Dialog>
  )
}

export default ReviewReportForm
