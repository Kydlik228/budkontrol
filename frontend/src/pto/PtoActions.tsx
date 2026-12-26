import Button from '../components/Button'
import type { ButtonSize } from '../components/buttonClass'
import { useDialog } from '../dialog/DialogContext'
import { isPto } from '../lib/permissions'
import { useOffice } from '../office/OfficeContext'
import CancelForm from '../requests/CancelForm'
import type { Request } from '../types'
import ApproveForm from './ApproveForm'
import PtoEditForm from './PtoEditForm'
import ReturnForm from './ReturnForm'

interface Props {
  request: Request
  size?: ButtonSize
  reviewOnly?: boolean // лише рішення, без редагування й видалення
}

function PtoActions({ request, size, reviewOnly }: Props) {
  const { role } = useOffice()
  const dialog = useDialog()
  if (!isPto(role)) return null

  return (
    <>
      {request.stage === 'new' && (
        <>
          <Button size={size} variant="primary" onClick={() => dialog.open(<ApproveForm request={request} />)}>Погодити</Button>
          <Button size={size} variant="danger" onClick={() => dialog.open(<ReturnForm request={request} />)}>На доопрацювання</Button>
        </>
      )}
      {!reviewOnly && (
        <>
          <Button size={size} onClick={() => dialog.open(<PtoEditForm request={request} />)}>Редагувати</Button>
          <Button size={size} variant="danger" onClick={() => dialog.open(<CancelForm request={request} />)}>Видалити</Button>
        </>
      )}
    </>
  )
}

export default PtoActions
