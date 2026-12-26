import Button from '../components/Button'
import Empty from '../components/Empty'
import PageHeading from '../components/PageHeading'
import Panel from '../components/Panel'
import { useSubmit } from '../hooks/useSubmit'
import { requestNo } from '../lib/finance'
import { formatTime, money } from '../lib/format'
import { canRestore } from '../lib/permissions'
import { useOffice } from '../office/OfficeContext'
import { requestBody, useOperation } from '../requests/useOperation'
import type { Request } from '../types'

function TrashPage() {
  const { requests, role } = useOffice()
  const items = requests
    .filter(r => canRestore(role, r))
    .sort((a, b) => Date.parse(b.cancelledAt ?? '') - Date.parse(a.cancelledAt ?? ''))

  return (
    <>
      <PageHeading title="Кошик" description="На відновлення є 7 діб від видалення. Час київський." />
      {!items.length && <Panel><Empty>Немає заявок, які можна відновити.</Empty></Panel>}
      <div className="flex flex-col gap-3">{items.map(r => <Item key={r.id} request={r} />)}</div>
    </>
  )
}

function Item({ request: r }: { request: Request }) {
  const operate = useOperation()
  const { error, loading, onSubmit } = useSubmit(() =>
    operate(requestBody('restoreRequest', r), { message: 'Заявку відновлено.' }))

  return (
    <Panel className="p-5">
      <form onSubmit={onSubmit} className="flex flex-col items-start gap-2">
        <h2 className="text-lg font-bold">№{requestNo(r)} · {r.project}</h2>
        <p>{r.person} · <b>{money(r.amount)}</b></p>
        <p className="text-sm text-muted">Видалено {formatTime(r.cancelledAt)} · {r.cancelledBy}</p>
        <p>Відновити до <b>{formatTime(r.restoreUntil)}</b></p>
        {error && <p role="alert" className="text-sm text-danger">{error}</p>}
        <Button type="submit" variant="primary" disabled={loading}>Відновити заявку</Button>
      </form>
    </Panel>
  )
}

export default TrashPage
