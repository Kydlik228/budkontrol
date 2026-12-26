import { useDialog } from '../dialog/DialogContext'
import { isReceipt } from '../lib/finance'
import { notify } from '../lib/notify'
import { useOffice } from '../office/OfficeContext'
import type { ReceiptType, Request } from '../types'
import ReceiptForm from './ReceiptForm'
import WorkForm from './WorkForm'

// Відкриває форми заявок виконроба.
export function useRequestForms() {
  const { projects, user } = useOffice()
  const dialog = useDialog()

  const open = (request?: Request, receiptType?: ReceiptType) => {
    const names = [...new Set([...projects.map(project => project.name), ...(request ? [request.project] : [])])]
    if (!names.length) {
      notify(user.tester
        ? 'У тестовому реєстрі ще немає об’єктів. Спершу додайте об’єкт у ролі «Тест · ВТВ».'
        : 'ВТВ або головний інженер має спочатку закріпити об’єкт за вашою командою.')
      return
    }
    const receipts = request ? isReceipt(request) : !!receiptType
    dialog.open(receipts
      ? <ReceiptForm type={receiptType} request={request} projects={names} />
      : <WorkForm request={request} projects={names} />)
  }

  return {
    createWork: () => open(),
    createReceipt: (type: ReceiptType) => open(undefined, type),
    edit: (request: Request) => open(request),
  }
}
