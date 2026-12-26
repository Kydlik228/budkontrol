import { isReceipt } from '../lib/finance'
import ReceiptGallery from '../requests/ReceiptGallery'
import { Documents } from '../requests/ReportEntry'
import type { Report, Request } from '../types'

function ReportDocuments({ request, report }: { request: Request; report: Report }) {
  if (isReceipt(request)) return <ReceiptGallery request={request} />
  return (
    <section className="flex flex-col gap-2 rounded-lg border border-line p-3">
      <h3 className="font-bold">Документи звіту</h3>
      {report.attachments?.length || report.files.length
        ? <Documents requestId={request.id} files={report.attachments} names={report.files} />
        : <p className="text-muted">Немає прикріплених документів.</p>}
      {report.note && <p>{report.note}</p>}
    </section>
  )
}

export default ReportDocuments
