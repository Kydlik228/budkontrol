import Empty from '../components/Empty'
import { paid, reported, sum, workSummary, workVolume } from '../lib/finance'
import { formatDate, money } from '../lib/format'
import { countRequests } from '../lib/plural'
import type { Request } from '../types'
import CoreSummary from './CoreSummary'
import { lastReview } from './exportRequests'
import { MEASURES, formatMeasure } from './measures'
import type { Measure } from './measures'
import QuickActions from './QuickActions'
import RequestLink from './RequestLink'
import StatusBadge from './StatusBadge'

interface Props {
  requests: Request[]
  tableOnly?: boolean // показувати таблицю й на телефоні
}

// На широкому екрані таблиця, на телефоні картки.
function RequestTable({ requests, tableOnly }: Props) {
  if (!requests.length) return <Empty>Немає заявок за вибраними умовами.</Empty>

  return (
    <>
      <div className={`overflow-x-auto ${tableOnly ? '' : 'max-md:hidden'}`}>
        <table className="data-table min-w-[850px] table-fixed">
          <thead>
            <tr>
              <th className="w-[15%]">Заявка / дата</th>
              <th className="w-[15%]">Виконроб / об’єкт</th>
              <th className="w-[16%]">Роботи / чеки</th>
              {MEASURES.map(measure => <th key={measure.label} className={measure.color}>{measure.label}</th>)}
              <th className="w-[12%]">Статус</th>
            </tr>
          </thead>
          <tbody>{requests.map(r => <Row key={r.id} request={r} />)}</tbody>
          <tfoot>
            <tr>
              <td colSpan={3}>ВСЬОГО · {countRequests(requests.length)}</td>
              {MEASURES.map(measure => <td key={measure.label} className={measure.color}>{money(sum(requests.map(measure.value)))}</td>)}
              <td />
            </tr>
          </tfoot>
        </table>
      </div>
      {!tableOnly && (
        <div className="flex flex-col gap-2 p-3 md:hidden">
          {requests.map(r => <Card key={r.id} request={r} />)}
        </div>
      )}
    </>
  )
}

function measureDate(measure: Measure, r: Request) {
  if (measure.value === paid && r.payments.length) return formatDate(r.payments.at(-1)?.date)
  if (measure.value === reported && reported(r) > 0) return formatDate(lastReview(r))
  return ''
}

function Row({ request: r }: { request: Request }) {
  return (
    <tr className="record break-words">
      <td>
        <RequestLink request={r} />
        <p className="text-xs text-muted">{formatDate(r.created)}</p>
        <p className="my-1 text-xs text-muted">Заявка: {money(r.amount)}</p>
        <QuickActions request={r} />
      </td>
      <td><b>{r.person}</b><p className="text-xs text-muted">{r.project}</p></td>
      <td>{workSummary(r)}<p className="text-xs text-muted">{workVolume(r)}</p></td>
      {MEASURES.map(measure => (
        <td key={measure.label} className={`text-[15px] font-bold ${measure.color}`}>
          {formatMeasure(measure, r)}
          <p className="text-xs font-normal">{measureDate(measure, r)}</p>
        </td>
      ))}
      <td><StatusBadge request={r} /></td>
    </tr>
  )
}

function Card({ request: r }: { request: Request }) {
  return (
    <article className="record flex flex-col gap-2 rounded-lg border border-line bg-white p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span><RequestLink request={r} /> · {formatDate(r.created)}</span>
        <StatusBadge request={r} />
      </div>
      <h3 className="font-bold">{r.project}</h3>
      <p className="text-[13px] text-muted">{r.person} · {workSummary(r)}</p>
      <CoreSummary request={r} />
      <QuickActions request={r} />
    </article>
  )
}

export default RequestTable
