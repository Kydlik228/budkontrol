import { useState } from 'react'
import PaymentTable from '../accounting/PaymentTable'
import PageHeading from '../components/PageHeading'
import Panel from '../components/Panel'
import TextField from '../components/TextField'
import { due, sum } from '../lib/finance'
import { money, today } from '../lib/format'
import { countRequests } from '../lib/plural'
import { ENGINEERS, TEAMS, teamColors } from '../lib/teams'
import { useOffice } from '../office/OfficeContext'
import FilterBar from '../requests/FilterBar'
import TeamSections from '../requests/TeamSections'
import { useFilters } from '../requests/useFilters'
import type { FilterValues } from '../requests/useFilters'
import type { Request } from '../types'

const personsOf = (requests: Request[]) => [...new Set(requests.map(r => r.person))].sort((a, b) => a.localeCompare(b, 'uk'))

// Список, за яким бухгалтер видає гроші.
function PaymentsPage() {
  const { active } = useOffice()
  const filters = useFilters('asc')
  const [date, setDate] = useState(today())
  const requests = filters.apply(active.filter(r => r.stage === 'approved' && due(r) > 0))

  return (
    <>
      <PageHeading
        title="Список оплат"
        description="Головний інженер → виконроб → заявки за номером. Введіть суму або виберіть весь залишок і натисніть «Записати»."
      />
      <div className="flex flex-col gap-5">
        <Panel className="flex flex-wrap items-end justify-between gap-4 p-5 max-md:p-4">
          <div>
            <p className="text-sm text-muted">Всього до видачі</p>
            <p className="text-3xl font-bold">{money(sum(requests.map(due)))}</p>
          </div>
          <TextField label="Дата видачі" type="date" max={today()} value={date} onChange={setDate} required />
        </Panel>

        <Panel className="p-5 max-md:p-4">
          <h2 className="text-lg font-bold">Підсумки поточного списку</h2>
          <p className="mb-4 text-sm text-muted">Треба отримати за погодженими заявками; суми зменшуються після видачі.</p>
          <Overview requests={requests} filters={filters.values} />
        </Panel>

        <Panel>
          <div className="p-5 max-md:p-4">
            <h2 className="text-lg font-bold">Черга на видачу</h2>
            <p className="text-sm text-muted">{countRequests(requests.length)}</p>
          </div>
          <FilterBar filters={filters} />
          <TeamSections
            requests={requests}
            team={filters.values.team}
            summary={items => <>Всього до видачі <b className="ml-1 text-lg">{money(sum(items.map(due)))}</b></>}
          >
            {items => items.length
              ? personsOf(items).map(person => (
                <PaymentTable key={person} person={person} requests={items.filter(r => r.person === person)} date={date} />
              ))
              : <p className="p-5 text-sm text-muted">Немає погоджених неоплачених заявок.</p>}
          </TeamSections>
        </Panel>
      </div>
    </>
  )
}

function Overview({ requests, filters }: { requests: Request[]; filters: FilterValues }) {
  const { directory } = useOffice()
  // Поки список не звужено, показуємо всіх виконробів команди, навіть із нульовою сумою.
  const showEveryone = !filters.project && !filters.query && !filters.status

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      {TEAMS.filter(team => !filters.team || filters.team === team).map(team => {
        const items = requests.filter(r => r.team === team)
        if (!items.length && !ENGINEERS.includes(team)) return null
        const members = showEveryone
          ? directory.filter(item => item.engineer === team && (!filters.person || filters.person === item.name)).map(item => item.name)
          : []
        const persons = [...new Set([...members, ...personsOf(items)])]
        const colors = teamColors(team)
        return (
          <section key={team} className={`overflow-hidden rounded-xl border ${colors.border}`}>
            <p className={`flex items-center justify-between gap-3 px-4 py-3 font-bold ${colors.heading}`}>
              Всього по {team} <strong className="text-xl">{money(sum(items.map(due)))}</strong>
            </p>
            {persons.map(person => (
              <p key={person} className="flex justify-between gap-3 border-t border-line px-4 py-2.5 text-sm">
                {person} <b>{money(sum(items.filter(r => r.person === person).map(due)))}</b>
              </p>
            ))}
            {!persons.length && <p className="px-4 py-2.5 text-sm text-muted">Немає сум до видачі</p>}
          </section>
        )
      })}
    </div>
  )
}

export default PaymentsPage
