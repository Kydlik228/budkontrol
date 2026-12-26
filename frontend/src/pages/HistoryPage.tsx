import { useState } from 'react'
import Button from '../components/Button'
import Empty from '../components/Empty'
import { fieldClass } from '../components/fieldClass'
import PageHeading from '../components/PageHeading'
import Panel from '../components/Panel'
import { requestNo } from '../lib/finance'
import { formatTime } from '../lib/format'
import { countOperations } from '../lib/plural'
import { useOffice } from '../office/OfficeContext'

const PAGE_SIZE = 100

// Усі дії, зокрема із заявками в кошику.
function HistoryPage() {
  const { requests } = useOffice()
  const [query, setQuery] = useState('')
  const [limit, setLimit] = useState(PAGE_SIZE)

  const text = query.trim().toLowerCase()
  const events = requests
    .flatMap(r => r.history.map(event => ({ ...event, details: `№${requestNo(r)} · ${r.title || r.project} · ${event.actor} (${event.role})` })))
    .filter(event => !text || `${event.action} ${event.details}`.toLowerCase().includes(text))
    .sort((a, b) => b.date.localeCompare(a.date))

  return (
    <>
      <PageHeading title="Історія операцій" description="Повна історія доступних операцій" />
      <Panel>
        <div className="flex flex-wrap items-center justify-between gap-3 p-5 max-md:p-4">
          <div>
            <h2 className="text-lg font-bold">Журнал дій</h2>
            <p className="text-sm text-muted">{countOperations(events.length)}</p>
          </div>
          <input
            type="search"
            aria-label="Пошук в історії"
            placeholder="Пошук за номером, дією або людиною"
            value={query}
            onChange={event => {
              setQuery(event.target.value)
              setLimit(PAGE_SIZE)
            }}
            className={`${fieldClass} md:w-80`}
          />
        </div>
        {!events.length && <Empty>Немає операцій.</Empty>}
        {events.slice(0, limit).map((event, index) => (
          <article key={index} className="record flex items-start justify-between gap-4 border-t border-line px-5 py-3 text-sm max-md:flex-col max-md:gap-1 max-md:px-4">
            <div>
              <b>{event.action}</b>
              <p className="text-muted">{event.details}</p>
            </div>
            <time className="shrink-0 text-muted">{formatTime(event.date)}</time>
          </article>
        ))}
        {events.length > limit && (
          <div className="border-t border-line p-4 text-center"><Button onClick={() => setLimit(limit + PAGE_SIZE)}>Показати ще</Button></div>
        )}
      </Panel>
    </>
  )
}

export default HistoryPage
