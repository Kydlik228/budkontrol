import { requestNo, workSummary } from '../lib/finance'
import type { Request } from '../types'

// Коротко про заявку вгорі форми.
function RequestSummary({ request }: { request: Request }) {
  return (
    <div className="rounded-lg bg-[#edf4f9] p-3">
      <b>№{requestNo(request)} · {request.project}</b>
      <p className="text-[13px] text-muted">{request.person} · {workSummary(request)}</p>
    </div>
  )
}

export default RequestSummary
