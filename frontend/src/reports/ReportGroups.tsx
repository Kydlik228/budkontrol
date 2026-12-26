import Button from '../components/Button'
import Empty from '../components/Empty'
import { useDialog } from '../dialog/DialogContext'
import { isReceipt, receiptLabel, sum } from '../lib/finance'
import { formatDate, formatTime, money } from '../lib/format'
import { TEAMS, teamColors } from '../lib/teams'
import RequestLink from '../requests/RequestLink'
import type { Report, Request } from '../types'
import PostingStatus from './PostingStatus'
import ReportActions from './ReportActions'
import ReportDetails from './ReportDetails'

export interface ReportItem {
  request: Request
  report: Report
}

// Звіти, розділені за головними інженерами.
function ReportGroups({ items, empty }: { items: ReportItem[]; empty: string }) {
  if (!items.length) return <Empty>{empty}</Empty>

  return TEAMS.map(team => {
    const group = items.filter(item => item.request.team === team)
    if (!group.length) return null
    const colors = teamColors(team)
    return (
      <section key={team} className={`mx-3 mb-5 overflow-hidden rounded-xl border max-md:mx-2 ${colors.border}`}>
        <div className={`flex items-center justify-between gap-3 border-b border-l-[5px] px-4 py-3 ${colors.heading} ${colors.border}`}>
          <h3 className="text-[17px] font-bold">{team}</h3>
          <b>{money(sum(group.map(item => item.report.amount)))}</b>
        </div>
        {group.map(item => <Card key={`${item.request.id}-${item.report.id}`} {...item} />)}
      </section>
    )
  })
}

function documentsLabel(request: Request, report: Report) {
  if (report.summaryOnly) return 'Зведена сума (без дати)'
  if (isReceipt(request)) return `Чеки: ${request.receipts?.length ?? 0}`
  return `Документи: ${report.attachments?.length ?? 0}`
}

function Card({ request, report }: ReportItem) {
  const dialog = useDialog()
  const { posting } = report

  return (
    <article className="record flex justify-between gap-4 border-b border-line p-4 last:border-0 max-md:flex-col">
      <div className="flex min-w-0 flex-col gap-1">
        <p className="flex flex-wrap items-center gap-2"><RequestLink request={request} /> <PostingStatus report={report} /></p>
        <h4 className="font-bold">{request.project}</h4>
        <p className="text-sm">{request.person} · {isReceipt(request) ? receiptLabel(request) : 'Звіт за роботи'}</p>
        <p className="text-[13px] text-muted">
          {formatDate(report.review || report.date)} · {documentsLabel(request, report)}
          {posting && ` · ${posting.actor} ${formatTime(posting.date)}`}
        </p>
        {posting?.reference && <p className="text-[13px] text-muted">Документ в обліковій програмі: {posting.reference}</p>}
      </div>
      <div className="flex shrink-0 flex-col gap-2 md:items-end">
        <strong className="text-xl">{money(report.amount)}</strong>
        <div className="flex flex-wrap gap-2 md:justify-end">
          <Button size="sm" onClick={() => dialog.open(<ReportDetails requestId={request.id} reportId={report.id} />)}>
            {isReceipt(request) ? 'Переглянути чеки' : 'Деталі звіту'}
          </Button>
          <ReportActions request={request} report={report} />
        </div>
      </div>
    </article>
  )
}

export default ReportGroups
