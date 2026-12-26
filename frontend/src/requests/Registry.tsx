import Button from '../components/Button'
import Panel from '../components/Panel'
import { due, sum } from '../lib/finance'
import { money } from '../lib/format'
import { notify } from '../lib/notify'
import { countRequests } from '../lib/plural'
import type { Request } from '../types'
import { exportRequests } from './exportRequests'
import FilterBar from './FilterBar'
import RequestTable from './RequestTable'
import TeamSections from './TeamSections'
import { useFilters } from './useFilters'

// Реєстр заявок із фільтрами та вивантаженням для всіх ролей, крім виконроба.
function Registry({ title, requests }: { title: string; requests: Request[] }) {
  const filters = useFilters()
  const visible = filters.apply(requests)

  const save = () => {
    exportRequests(visible)
    notify('Реєстр експортовано у CSV.')
  }

  return (
    <Panel>
      <div className="flex items-center justify-between gap-3 p-5 max-md:p-4">
        <div>
          <h2 className="text-lg font-bold">{title}</h2>
          <p className="text-sm text-muted">{countRequests(visible.length)}</p>
        </div>
        <Button size="sm" onClick={save}>Експорт CSV</Button>
      </div>
      <FilterBar filters={filters} />
      <TeamSections
        requests={visible}
        team={filters.values.team}
        summary={items => `${countRequests(items.length)} · Треба отримати ${money(sum(items.map(due)))}`}
      >
        {items => <RequestTable requests={items} />}
      </TeamSections>
    </Panel>
  )
}

export default Registry
