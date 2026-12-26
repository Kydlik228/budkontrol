import { useState } from 'react'
import CorrectionsPanel from '../accounting/CorrectionsPanel'
import Button from '../components/Button'
import PageHeading from '../components/PageHeading'
import Panel from '../components/Panel'
import { postingEntries, sum } from '../lib/finance'
import { money } from '../lib/format'
import { useOffice } from '../office/OfficeContext'
import ReportGroups from '../reports/ReportGroups'
import FilterBar from '../requests/FilterBar'
import { useFilters } from '../requests/useFilters'

type Mode = 'pending' | 'done' | 'all'

// Погоджені звіти й чеки, які бухгалтер проводить в обліковій програмі.
function PostingPage() {
  const { active } = useOffice()
  const filters = useFilters()
  const [mode, setMode] = useState<Mode>('pending')

  const requests = filters.apply(active)
  const all = requests.flatMap(request => postingEntries(request).map(report => ({ request, report })))
  const lists = {
    pending: all.filter(item => !item.report.posting),
    done: all.filter(item => item.report.posting),
    all,
  }
  const modes: { value: Mode; label: string }[] = [
    { value: 'pending', label: 'До проведення' },
    { value: 'done', label: 'Проведено' },
    { value: 'all', label: 'Усі' },
  ]

  return (
    <>
      <PageHeading
        title="Звіти · Облікова програма"
        description="Погоджені ВТВ звіти та чеки. Бухгалтер проводить їх в обліковій програмі і підтверджує тут."
      />
      <CorrectionsPanel requests={requests} />
      <Panel>
        <div className="flex flex-wrap items-center gap-2 p-5 max-md:p-4">
          {modes.map(({ value, label }) => (
            <Button key={value} variant={mode === value ? 'primary' : 'default'} aria-pressed={mode === value} onClick={() => setMode(value)}>
              {label} ({lists[value].length})
            </Button>
          ))}
          <strong className="ml-auto text-xl">{money(sum(lists[mode].map(item => item.report.amount)))}</strong>
        </div>
        <FilterBar filters={filters} />
        <ReportGroups items={lists[mode]} empty="Немає записів за вибраними умовами." />
      </Panel>
    </>
  )
}

export default PostingPage
