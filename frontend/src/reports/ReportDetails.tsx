import Dialog from '../dialog/Dialog'
import { isReceipt, receiptLabel, reportEntries, requestNo } from '../lib/finance'
import { formatTime, money } from '../lib/format'
import { useOffice } from '../office/OfficeContext'
import type { Report, Request } from '../types'
import PostingStatus from './PostingStatus'
import ReportActions from './ReportActions'
import ReportDocuments from './ReportDocuments'

// Один звіт із документами. Дані беруться за номером, тому завжди свіжі.
function ReportDetails({ requestId, reportId }: { requestId: number; reportId: string }) {
  const { active } = useOffice()
  const request = active.find(r => r.id === requestId)
  const report = request && reportEntries(request).find(item => item.id === reportId)

  if (!report) return <Dialog title={`Звіт за заявкою №${requestId}`}><p>Звіту більше немає в реєстрі.</p></Dialog>
  const title = isReceipt(request) ? receiptLabel(request) : 'Звіт за заявкою'
  return <Dialog title={`${title} · №${requestNo(request)}`} wide><Content request={request} report={report} /></Dialog>
}

function Content({ request, report }: { request: Request; report: Report }) {
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-[#edf4f9] p-3">
        <span><b>{request.project}</b> · {request.person}</span>
        <b className="text-2xl">{money(report.amount)}</b>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <PostingStatus report={report} />
        <ReportActions request={request} report={report} />
      </div>
      {report.posting && (
        <p className="text-sm text-muted">
          {report.posting.actor} · {formatTime(report.posting.date)}
          {report.posting.reference && ` · Документ: ${report.posting.reference}`}
        </p>
      )}
      <ReportDocuments request={request} report={report} />
    </>
  )
}

export default ReportDetails
