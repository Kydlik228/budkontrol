import { ApiError } from '../api'
import Button from '../components/Button'
import { fieldClass } from '../components/fieldClass'
import { useSubmit } from '../hooks/useSubmit'
import { parseAmount } from '../lib/amount'
import { due, paid, requestNo, sum, workSummary } from '../lib/finance'
import { formatDate, money } from '../lib/format'
import { useOffice } from '../office/OfficeContext'
import { DUE, RECEIVED } from '../requests/measures'
import RequestLink from '../requests/RequestLink'
import { PostingBadge } from '../requests/StatusBadge'
import { requestBody, useOperation } from '../requests/useOperation'
import type { Request } from '../types'
import FullAmountCheck from './FullAmountCheck'

interface Props {
  person: string
  requests: Request[]
  date: string // дата видачі, спільна для всього списку
}

// Заявки одного виконроба, за якими треба видати гроші.
function PaymentTable({ person, requests, date }: Props) {
  return (
    <div className="border-t border-line first:border-0">
      <h4 className="flex flex-wrap items-baseline justify-between gap-2 px-4 py-3">
        <b>{person}</b>
        <span className="text-sm text-muted">Всього до видачі: <b className="text-ink">{money(sum(requests.map(due)))}</b></span>
      </h4>
      <div className="overflow-x-auto">
        <table className="data-table min-w-[850px]">
          <thead>
            <tr>
              <th>№ заявки</th><th>Об’єкт / роботи</th><th>Сума заявки</th>
              <th className={RECEIVED.color}>{RECEIVED.label}</th>
              <th className={DUE.color}>{DUE.label}</th>
              <th className="w-48">Видано зараз, грн</th><th>Дія</th>
            </tr>
          </thead>
          <tbody>{requests.map(r => <Row key={r.id} request={r} date={date} />)}</tbody>
          <tfoot>
            <tr>
              <td colSpan={2}>Всього по {person}</td>
              <td>{money(sum(requests.map(r => r.amount)))}</td>
              <td className={RECEIVED.color}>{money(sum(requests.map(paid)))}</td>
              <td className={DUE.color}>{money(sum(requests.map(due)))}</td>
              <td colSpan={2} />
            </tr>
          </tfoot>
        </table>
      </div>
    </div>
  )
}

function Row({ request: r, date }: { request: Request; date: string }) {
  const { paymentDrafts, setPaymentDraft } = useOffice()
  const operate = useOperation()
  const draft = paymentDrafts[r.id]
  // Платимо за заявку в тому стані, який бачив бухгалтер, коли почав вводити суму.
  const request = draft?.request ?? r
  const change = (next: { amount?: string; full?: boolean }) =>
    setPaymentDraft(r.id, { ...(draft ?? { amount: '', full: false, request }), ...next })

  const { error, loading, onSubmit } = useSubmit(async () => {
    const max = due(request)
    const amount = draft?.full ? max : parseAmount(draft?.amount ?? '', max)
    try {
      await operate(
        requestBody('pay', request, { amount, date, method: 'Не вказано', note: 'Видача за списком бухгалтерії' }),
        { message: `Записано видачу за заявкою №${requestNo(r)}` },
      )
    } catch (err) {
      // Заявку змінив хтось інший: суму треба ввести за новими даними.
      if (err instanceof ApiError && err.status === 409) setPaymentDraft(r.id, null)
      throw err
    }
    setPaymentDraft(r.id, null)
  })
  const formId = `pay-${r.id}`

  return (
    <tr className="record">
      <td><RequestLink request={r} /><p className="text-xs text-muted">{formatDate(r.created)}</p></td>
      <td className="min-w-40">
        <b>{r.project}</b>
        <p className="mb-1 text-xs text-muted">{workSummary(r)}</p>
        <PostingBadge request={r} />
      </td>
      <td className="font-bold whitespace-nowrap">
        {money(r.amount)}
        {r.approved !== r.amount && <p className="text-xs font-normal">Погоджено: {money(r.approved)}</p>}
      </td>
      <td className={`font-bold whitespace-nowrap ${RECEIVED.color}`}>{money(paid(r))}</td>
      <td className={`font-bold whitespace-nowrap ${DUE.color}`}>{money(due(r))}</td>
      <td>
        <form id={formId} onSubmit={onSubmit}>
          <FullAmountCheck checked={draft?.full ?? false} onChange={full => change({ full })} />
          {!draft?.full && (
            <input
              aria-label={`Видано за заявкою ${requestNo(r)}`}
              type="number"
              inputMode="decimal"
              min="0.01"
              step="0.01"
              max={due(request)}
              required
              placeholder="0,00"
              value={draft?.amount ?? ''}
              onChange={event => change({ amount: event.target.value })}
              className={fieldClass}
            />
          )}
          {error && <p role="alert" className="mt-1 text-xs text-danger">{error}</p>}
        </form>
      </td>
      <td><Button type="submit" form={formId} size="sm" variant="primary" disabled={loading}>Записати</Button></td>
    </tr>
  )
}

export default PaymentTable
