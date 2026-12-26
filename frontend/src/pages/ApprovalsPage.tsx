import Button from '../components/Button'
import PageHeading from '../components/PageHeading'
import Panel from '../components/Panel'
import { useDialog } from '../dialog/DialogContext'
import { isReceipt, workSummary, workVolume } from '../lib/finance'
import { formatDate, money } from '../lib/format'
import { countRequests } from '../lib/plural'
import { useOffice } from '../office/OfficeContext'
import PtoActions from '../pto/PtoActions'
import FilterBar from '../requests/FilterBar'
import { DuplicateWarning } from '../requests/ReceiptGallery'
import RequestDetails from '../requests/RequestDetails'
import RequestLink from '../requests/RequestLink'
import StatusBadge from '../requests/StatusBadge'
import TeamSections from '../requests/TeamSections'
import { useFilters } from '../requests/useFilters'
import type { Request } from '../types'

// Черга нових заявок, які чекають рішення ВТВ.
function ApprovalsPage() {
  const { active } = useOffice()
  const filters = useFilters()
  const requests = filters.apply(active.filter(r => r.stage === 'new'))

  return (
    <>
      <PageHeading title="Погодження заявок" description="Нові заявки, що потребують рішення ВТВ" />
      <Panel>
        <p className="p-5 text-sm text-muted max-md:p-4">{countRequests(requests.length)}</p>
        <FilterBar filters={filters} />
        <TeamSections requests={requests} team={filters.values.team} summary={items => countRequests(items.length)}>
          {items => items.length
            ? items.map(r => <Card key={r.id} request={r} />)
            : <p className="p-5 text-sm text-muted">Немає заявок на погодженні.</p>}
        </TeamSections>
      </Panel>
    </>
  )
}

function Card({ request: r }: { request: Request }) {
  const dialog = useDialog()

  return (
    <article className="record flex justify-between gap-5 border-b border-line p-4 last:border-0 max-md:flex-col">
      <div className="flex min-w-0 flex-col gap-1.5">
        <p className="flex flex-wrap items-center gap-2">
          <RequestLink request={r} /> <span className="text-sm text-muted">{formatDate(r.created)}</span> <StatusBadge request={r} />
        </p>
        <h3 className="text-lg font-bold">{r.project}</h3>
        <p className="text-sm text-muted">{r.person}{!isReceipt(r) && ` · Виконавець: ${r.executor || '—'}`}</p>
        <p>{workSummary(r)} · {workVolume(r)}</p>
        <DuplicateWarning request={r} />
      </div>
      <div className="flex shrink-0 flex-col gap-2 md:max-w-80 md:items-end">
        <p className="text-sm text-muted">Запитано <strong className="ml-1 text-2xl text-ink">{money(r.amount)}</strong></p>
        <div className="flex flex-wrap gap-2 max-md:*:flex-1 md:justify-end">
          <PtoActions request={r} reviewOnly />
          <Button onClick={() => dialog.open(<RequestDetails id={r.id} />)}>
            {isReceipt(r) ? 'Переглянути чеки' : 'Переглянути роботи'}
          </Button>
        </div>
      </div>
    </article>
  )
}

export default ApprovalsPage
