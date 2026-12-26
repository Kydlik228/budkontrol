import Button from '../components/Button'
import { useDialog } from '../dialog/DialogContext'
import { due, isReceipt, postingEntries, refundable } from '../lib/finance'
import { isAccountant } from '../lib/permissions'
import { useOffice } from '../office/OfficeContext'
import type { Request } from '../types'
import PayForm from './PayForm'
import PostingForm from './PostingForm'
import RefundForm from './RefundForm'

// Дії бухгалтера в картці заявки.
function AccountantActions({ request }: { request: Request }) {
  const { role } = useOffice()
  const dialog = useDialog()
  if (!isAccountant(role)) return null

  const receiptReport = isReceipt(request) ? postingEntries(request).find(report => !report.posting) : undefined

  return (
    <>
      {request.stage === 'approved' && due(request) > 0 && (
        <Button variant="primary" onClick={() => dialog.open(<PayForm request={request} />)}>Зафіксувати оплату</Button>
      )}
      {refundable(request) > 0 && (
        <Button onClick={() => dialog.open(<RefundForm request={request} />)}>Повернення залишку</Button>
      )}
      {receiptReport && (
        <Button onClick={() => dialog.open(<PostingForm request={request} report={receiptReport} />)}>Проведено в обліковій програмі</Button>
      )}
    </>
  )
}

export default AccountantActions
