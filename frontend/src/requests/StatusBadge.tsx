import Badge from '../components/Badge'
import type { Tone } from '../components/Badge'
import TestTag from '../components/TestTag'
import { STATUSES, postingEntries, statusOf } from '../lib/finance'
import type { Status } from '../lib/finance'
import type { Request } from '../types'

const TONES: Record<Status, Tone> = {
  cancelled: 'red',
  reconcile: 'amber',
  new: 'blue',
  returned: 'red',
  approved: 'teal',
  partial: 'amber',
  paid: 'blue',
  report: 'violet',
  balance: 'amber',
  closed: 'green',
  posting: 'amber',
}

function StatusBadge({ request }: { request: Request }) {
  const status = statusOf(request)
  return (
    <span className="inline-flex flex-wrap items-center gap-1">
      <TestTag />
      <Badge tone={TONES[status]}>{STATUSES[status]}</Badge>
      {status !== 'posting' && <PostingBadge request={request} />}
    </span>
  )
}

// Скільки погоджених звітів уже проведено в обліковій програмі.
export function PostingBadge({ request }: { request: Request }) {
  const entries = postingEntries(request)
  if (!entries.length) return null
  const done = entries.filter(entry => entry.posting).length
  const text = done === entries.length ? 'проведено' : done ? `${done}/${entries.length}` : 'очікує'
  return <Badge tone={done === entries.length ? 'green' : 'amber'}>Облік: {text}</Badge>
}

export default StatusBadge
