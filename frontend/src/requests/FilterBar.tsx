import type { ReactNode } from 'react'
import { fieldClass } from '../components/fieldClass'
import { STATUSES } from '../lib/finance'
import type { Status } from '../lib/finance'
import { isForeman } from '../lib/permissions'
import { TEAMS } from '../lib/teams'
import { useOffice } from '../office/OfficeContext'
import type { Filters, SortOrder } from './useFilters'

const unique = (values: string[]) => [...new Set(values)].sort((a, b) => a.localeCompare(b, 'uk'))

function FilterBar({ filters, sortable = true }: { filters: Filters; sortable?: boolean }) {
  const { role, active, projects } = useOffice()
  const { values, change } = filters
  const statuses = (Object.keys(STATUSES) as Status[]).filter(status => status !== 'cancelled')

  return (
    <div className="flex flex-wrap gap-2 px-5 pb-4 max-md:px-4">
      {sortable && <NumberOrder filters={filters} />}
      <input
        type="search"
        aria-label="Пошук"
        placeholder="Пошук за номером, назвою, виконробом"
        value={values.query}
        onChange={event => change({ query: event.target.value })}
        className={`${fieldClass} md:w-auto md:min-w-60 md:flex-1`}
      />
      <Choice label="Об’єкт" all="Всі об’єкти" value={values.project} onChange={project => change({ project })}>
        {unique([...projects.map(project => project.name), ...active.map(r => r.project)]).map(name => <option key={name}>{name}</option>)}
      </Choice>
      <Choice label="Статус" all="Всі статуси" value={values.status} onChange={status => change({ status: status as Status })}>
        {statuses.map(status => <option key={status} value={status}>{STATUSES[status]}</option>)}
      </Choice>
      {!isForeman(role) && (
        <>
          <Choice label="Виконроб" all="Всі виконроби" value={values.person} onChange={person => change({ person })}>
            {unique(active.map(r => r.person)).map(name => <option key={name}>{name}</option>)}
          </Choice>
          <Choice label="Головний інженер" all="Всі інженери" value={values.team} onChange={team => change({ team })}>
            {TEAMS.map(team => <option key={team}>{team}</option>)}
          </Choice>
        </>
      )}
    </div>
  )
}

export function NumberOrder({ filters }: { filters: Filters }) {
  return (
    <select
      aria-label="Сортування за номером"
      value={filters.order}
      onChange={event => filters.setOrder(event.target.value as SortOrder)}
      className={`${fieldClass} md:w-auto`}
    >
      <option value="asc">№ від меншого до більшого</option>
      <option value="desc">№ від більшого до меншого</option>
    </select>
  )
}

interface ChoiceProps {
  label: string
  all: string
  value: string
  onChange: (value: string) => void
  children: ReactNode
}

function Choice({ label, all, value, onChange, children }: ChoiceProps) {
  return (
    <select aria-label={label} value={value} onChange={event => onChange(event.target.value)} className={`${fieldClass} md:w-auto md:max-w-52`}>
      <option value="">{all}</option>
      {children}
    </select>
  )
}

export default FilterBar
