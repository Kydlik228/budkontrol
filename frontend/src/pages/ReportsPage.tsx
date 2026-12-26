import PageHeading from '../components/PageHeading'
import Panel from '../components/Panel'
import ForemanReports from '../foreman/ForemanReports'
import { pendingReports } from '../lib/finance'
import { isForeman } from '../lib/permissions'
import { useOffice } from '../office/OfficeContext'
import ReportGroups from '../reports/ReportGroups'
import FilterBar from '../requests/FilterBar'
import { useFilters } from '../requests/useFilters'

// Виконроб тут подає звіти, а ВТВ їх погоджує.
function ReportsPage() {
  const { role } = useOffice()
  return isForeman(role) ? <ForemanReports /> : <ReviewQueue />
}

function ReviewQueue() {
  const { active } = useOffice()
  const filters = useFilters()
  const items = filters.apply(active).flatMap(request => pendingReports(request).map(report => ({ request, report })))

  return (
    <>
      <PageHeading title="Погодження звітів" description="Перегляньте суму та документи, погодьте або поверніть виконробу." />
      <Panel className="pt-5 max-md:pt-4">
        <FilterBar filters={filters} />
        <ReportGroups items={items} empty="Немає звітів на погодженні." />
      </Panel>
    </>
  )
}

export default ReportsPage
