import Button from '../components/Button'
import { useDialog } from '../dialog/DialogContext'
import ForemanActions from '../foreman/ForemanActions'
import PtoActions from '../pto/PtoActions'
import type { Request } from '../types'
import RequestDetails from './RequestDetails'

// Кнопки біля заявки в реєстрі.
function QuickActions({ request }: { request: Request }) {
  const dialog = useDialog()

  return (
    <div className="flex flex-wrap gap-1.5 max-md:*:flex-1">
      <ForemanActions request={request} size="sm" />
      <PtoActions request={request} size="sm" reviewOnly />
      <Button size="sm" onClick={() => dialog.open(<RequestDetails id={request.id} />)}>Деталі</Button>
    </div>
  )
}

export default QuickActions
