import Button from '../components/Button'
import Empty from '../components/Empty'
import PageHeading from '../components/PageHeading'
import Panel from '../components/Panel'
import { downloadCsv } from '../lib/csv'
import { due, outstanding, postingEntries, requestNo, sum } from '../lib/finance'
import { formatDate, money } from '../lib/format'
import { notify } from '../lib/notify'
import { countOperations } from '../lib/plural'
import { useOffice } from '../office/OfficeContext'
import FilterBar from '../requests/FilterBar'
import RequestLink from '../requests/RequestLink'
import { useFilters } from '../requests/useFilters'
import type { Payment, Report, Request } from '../types'

const LEDGERS = {
  issued: {
    title: 'Видано коштів',
    description: 'Окремі фактичні видачі коштів за заявками',
    journal: 'Журнал видач',
    columns: ['Сума видана', 'Примітка', 'Залишок до видачі (поточний)'],
    entries: (r: Request): (Payment | Report)[] => r.payments,
    balance: due,
  },
  reported: {
    title: 'Відзвітовано коштів',
    description: 'Погоджені ВТВ звіти, включно з відшкодуваннями чеків до оплати',
    journal: 'Журнал звітів',
    columns: ['Сума', 'Кому / за що', 'Залишок до закриття (поточний)', 'Примітка ВТВ', 'Дата погодження'],
    entries: (r: Request): (Payment | Report)[] => postingEntries(r),
    balance: outstanding,
  },
}

// Журнал видач або журнал погоджених звітів.
function LedgerPage({ type }: { type: keyof typeof LEDGERS }) {
  const { active } = useOffice()
  const filters = useFilters()
  const { title, description, journal, columns, entries, balance } = LEDGERS[type]
  const rows = filters.apply(active)
    .flatMap(request => entries(request).map(entry => ({ request, entry })))
    .sort((a, b) => b.entry.date.localeCompare(a.entry.date))

  const save = () => {
    downloadCsv([
      ['Дата', '№ заявки', 'Виконроб', 'Назва об’єкта', 'Сума', 'Примітка / кому за що', 'Поточний залишок'],
      ...rows.map(({ request: r, entry }) =>
        [formatDate(entry.date), requestNo(r), r.person, r.project, entry.amount, entry.note, balance(r)]),
    ], `budkontrol-${type}.csv`)
    notify('Журнал експортовано у CSV.')
  }

  return (
    <>
      <PageHeading title={title} description={description} />
      <Panel>
        <div className="flex items-center justify-between gap-3 p-5 max-md:p-4">
          <div>
            <h2 className="text-lg font-bold">{journal}</h2>
            <p className="text-sm text-muted">{countOperations(rows.length)}</p>
          </div>
          <Button size="sm" onClick={save}>Експорт CSV</Button>
        </div>
        <FilterBar filters={filters} sortable={false} />
        {!rows.length && <Empty>Немає операцій.</Empty>}
        {rows.length > 0 && (
          <div className="overflow-x-auto">
            <table className="data-table min-w-[850px]">
              <thead>
                <tr>
                  <th>Дата</th><th>№ заявки</th><th>Виконроб</th><th>Назва об’єкта</th>
                  {columns.map(column => <th key={column}>{column}</th>)}
                </tr>
              </thead>
              <tbody>
                {rows.map(({ request: r, entry }, index) => (
                  <tr key={index} className="record">
                    <td className="whitespace-nowrap">{formatDate(entry.date)}</td>
                    <td className="whitespace-nowrap"><RequestLink request={r} /></td>
                    <td>{r.person}</td>
                    <td>{r.project}</td>
                    <td className="font-bold whitespace-nowrap">{money(entry.amount)}</td>
                    <td className="min-w-40">{entry.note || '—'}</td>
                    <td className="whitespace-nowrap">{money(balance(r))}</td>
                    {'review' in entry && <><td>{entry.comment || '—'}</td><td>{formatDate(entry.review)}</td></>}
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr>
                  <td colSpan={4}>ВСЬОГО</td>
                  <td className="whitespace-nowrap">{money(sum(rows.map(row => row.entry.amount)))}</td>
                  <td colSpan={columns.length - 1} />
                </tr>
              </tfoot>
            </table>
          </div>
        )}
      </Panel>
    </>
  )
}

export default LedgerPage
