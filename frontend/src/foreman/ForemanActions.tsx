import Button from '../components/Button'
import type { ButtonSize } from '../components/buttonClass'
import { useDialog } from '../dialog/DialogContext'
import { canForemanEdit, canReport } from '../lib/permissions'
import { useOffice } from '../office/OfficeContext'
import CancelForm from '../requests/CancelForm'
import type { Request } from '../types'
import ReportForm from './ReportForm'
import { useRequestForms } from './useRequestForms'

// Що виконроб може зробити зі своєю заявкою.
function ForemanActions({ request, size }: { request: Request; size?: ButtonSize }) {
  const { role } = useOffice()
  const dialog = useDialog()
  const forms = useRequestForms()

  if (canForemanEdit(role, request)) {
    return (
      <>
        <Button size={size} variant="primary" onClick={() => forms.edit(request)}>
          {request.stage === 'returned' ? 'Виправити' : 'Редагувати'}
        </Button>
        <Button size={size} variant="danger" onClick={() => dialog.open(<CancelForm request={request} />)}>Видалити</Button>
      </>
    )
  }
  if (!canReport(role, request)) return null
  return <Button size={size} variant="primary" onClick={() => dialog.open(<ReportForm request={request} />)}>Подати звіт</Button>
}

export default ForemanActions
