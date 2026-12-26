import PostingForm from '../accounting/PostingForm'
import Button from '../components/Button'
import { useDialog } from '../dialog/DialogContext'
import { isReceipt } from '../lib/finance'
import { isAccountant, isPto } from '../lib/permissions'
import { useOffice } from '../office/OfficeContext'
import EditReportForm from '../pto/EditReportForm'
import ReviewReportForm from '../pto/ReviewReportForm'
import TransferReportForm from '../pto/TransferReportForm'
import type { Report, Request } from '../types'

interface Props {
  request: Request
  report: Report
  canCorrect?: boolean // також виправлення й перенесення звіту
}

// Що поточна роль може зробити зі звітом.
function ReportActions({ request, report, canCorrect }: Props) {
  const { role } = useOffice()
  const dialog = useDialog()
  const correctable = canCorrect && isPto(role) && !isReceipt(request) && report.state !== 'moved'

  return (
    <>
      {isPto(role) && report.state === 'pending' && (
        <>
          <Button size="sm" variant="primary" onClick={() => dialog.open(<ReviewReportForm request={request} report={report} accept />)}>
            Погодити звіт
          </Button>
          <Button size="sm" variant="danger" onClick={() => dialog.open(<ReviewReportForm request={request} report={report} accept={false} />)}>
            Повернути
          </Button>
        </>
      )}
      {isAccountant(role) && report.state === 'accepted' && !report.posting && (
        <Button size="sm" variant="primary" onClick={() => dialog.open(<PostingForm request={request} report={report} />)}>
          Проведено в обліковій програмі
        </Button>
      )}
      {correctable && (
        <Button size="sm" onClick={() => dialog.open(<EditReportForm request={request} report={report} />)}>Редагувати розписку</Button>
      )}
      {correctable && report.state !== 'rejected' && (
        <Button size="sm" onClick={() => dialog.open(<TransferReportForm request={request} report={report} />)}>Перенести розписку</Button>
      )}
    </>
  )
}

export default ReportActions
