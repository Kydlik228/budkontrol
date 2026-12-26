import Button from '../components/Button'
import { useDialog } from '../dialog/DialogContext'
import { requestNo, workSummary, workVolume } from '../lib/finance'
import { formatDate } from '../lib/format'
import { canReport } from '../lib/permissions'
import { useOffice } from '../office/OfficeContext'
import CoreSummary from '../requests/CoreSummary'
import RequestDetails from '../requests/RequestDetails'
import StatusBadge from '../requests/StatusBadge'
import type { Request } from '../types'
import ForemanActions from './ForemanActions'
import ReportForm from './ReportForm'
import ReviewNote from './ReviewNote'

const ForemanCards = ({ requests }: { requests: Request[] }) => (
  <div className="grid gap-3 xl:grid-cols-2">{requests.map(r => <Card key={r.id} request={r} />)}</div>
)

function Card({ request: r }: { request: Request }) {
  const { role, user } = useOffice()
  const dialog = useDialog()
  const showDetails = () => dialog.open(<RequestDetails id={r.id} />)
  // Натискання на картку веде до найпотрібнішого: звіту або деталей.
  const openMain = () => (canReport(role, r) ? dialog.open(<ReportForm request={r} />) : showDetails())

  return (
    <article
      onClick={event => !(event.target as HTMLElement).closest('button') && openMain()}
      className="record flex min-w-0 cursor-pointer flex-col gap-2 rounded-xl border border-line bg-white p-4 hover:border-[#81b7a5] max-md:p-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-[13px] font-bold text-brand">№{requestNo(r)} · {formatDate(r.created)}</span>
        <StatusBadge request={r} />
      </div>
      <h3 className="text-lg font-bold">
        <button type="button" onClick={openMain} className="text-left hover:underline">{workSummary(r)}</button>
      </h3>
      <p className="text-[15px] text-[#285d50]">Обсяг: <b>{workVolume(r)}</b></p>
      <p className="text-sm text-muted">{user.tester && `${r.person} · `}{r.project}</p>
      {r.stage === 'returned' && <ReviewNote request={r} />}
      <CoreSummary request={r} compact />
      <div className="mt-auto flex flex-wrap gap-2 pt-1 *:flex-1">
        <ForemanActions request={r} />
        <Button onClick={showDetails}>Деталі</Button>
      </div>
    </article>
  )
}

export default ForemanCards
