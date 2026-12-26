import Empty from '../components/Empty'
import PageHeading from '../components/PageHeading'
import Panel from '../components/Panel'
import { useDialog } from '../dialog/DialogContext'
import { available, requestNo, workSummary } from '../lib/finance'
import { formatDate, money } from '../lib/format'
import { canReport } from '../lib/permissions'
import { useOffice } from '../office/OfficeContext'
import { NumberOrder } from '../requests/FilterBar'
import { useFilters } from '../requests/useFilters'
import ReportForm from './ReportForm'

// Заявки, за якими виконроб може подати звіт.
function ForemanReports() {
  const { active, role } = useOffice()
  const dialog = useDialog()
  const filters = useFilters()
  const ready = filters.apply(active.filter(r => canReport(role, r)))

  return (
    <>
      <PageHeading title="Відзвітуватися по заявці" description="Натисніть на потрібну заявку." />
      <Panel className="flex flex-col gap-3 p-5 max-md:p-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-bold">Доступні заявки <span className="text-sm font-normal text-muted">{ready.length}</span></h2>
          <NumberOrder filters={filters} />
        </div>
        {!ready.length && <Empty>Немає заявок, доступних для звітування.</Empty>}
        {ready.map(r => (
          <button
            key={r.id}
            type="button"
            onClick={() => dialog.open(<ReportForm request={r} />)}
            className="record flex items-center justify-between gap-4 rounded-xl border border-[#d5e5de] bg-white p-4 text-left hover:border-brand hover:bg-[#f3fbf7] max-md:flex-col max-md:items-stretch"
          >
            <span className="flex min-w-0 flex-col gap-1">
              <span className="text-[13px] text-muted">№{requestNo(r)} · {formatDate(r.created)}</span>
              <strong className="text-[17px]">{r.project}</strong>
              <span className="text-sm text-[#516473]">{workSummary(r)}</span>
            </span>
            <span className="flex shrink-0 flex-col gap-1 md:text-right">
              <span className="text-[13px] text-muted">Можна відзвітувати</span>
              <b className="text-lg text-[#176b57]">{money(available(r))}</b>
              <span className="rounded-lg bg-brand px-3 py-2 text-center text-sm font-semibold text-white">Подати звіт</span>
            </span>
          </button>
        ))}
      </Panel>
    </>
  )
}

export default ForemanReports
