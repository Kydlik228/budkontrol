import { useDialog } from '../dialog/DialogContext'
import { requestNo } from '../lib/finance'
import type { Request } from '../types'
import RequestDetails from './RequestDetails'

function RequestLink({ request }: { request: Request }) {
  const dialog = useDialog()
  return (
    <button type="button" className="font-bold text-brand underline" onClick={() => dialog.open(<RequestDetails id={request.id} />)}>
      №{requestNo(request)}
    </button>
  )
}

export default RequestLink
