import Button from '../components/Button'
import { useDialog } from '../dialog/DialogContext'
import type { Request } from '../types'
import RequestDetails from './RequestDetails'

// Кнопки біля заявки в реєстрі.
function QuickActions({ request }: { request: Request }) {
  const dialog = useDialog()

  return (
    <div className="flex flex-wrap gap-1.5 max-md:*:flex-1">
      <Button size="sm" onClick={() => dialog.open(<RequestDetails id={request.id} />)}>Деталі</Button>
    </div>
  )
}

export default QuickActions
