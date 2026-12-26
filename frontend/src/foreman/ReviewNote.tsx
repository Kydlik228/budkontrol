import { flagSummary } from '../lib/finance'
import type { Request } from '../types'

// Що ВТВ просить виправити.
function ReviewNote({ request }: { request: Request }) {
  if (!request.note) return null
  return (
    <div className="rounded-lg bg-[#fff1e0] p-2.5 text-sm text-[#824a18]">
      <b>{flagSummary(request) || (request.stage === 'returned' ? 'Що виправити:' : 'Коментар ВТВ')}</b>
      <p className="whitespace-pre-wrap">{request.note}</p>
    </div>
  )
}

export default ReviewNote
