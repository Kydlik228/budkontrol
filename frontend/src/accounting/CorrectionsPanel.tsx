import Badge from '../components/Badge'
import Button from '../components/Button'
import Panel from '../components/Panel'
import { useDialog } from '../dialog/DialogContext'
import { formatDate } from '../lib/format'
import { isAccountant } from '../lib/permissions'
import { useOffice } from '../office/OfficeContext'
import RequestLink from '../requests/RequestLink'
import type { Request } from '../types'
import CorrectionForm from './CorrectionForm'

// Завдання бухгалтеру: ВТВ змінив те, що вже могли провести.
function CorrectionsPanel({ requests }: { requests: Request[] }) {
  const { role } = useOffice()
  const dialog = useDialog()
  const items = requests
    .flatMap(request => (request.corrections ?? []).map(correction => ({ request, correction })))
    .sort((a, b) => b.correction.date.localeCompare(a.correction.date))
  if (!items.length) return null

  return (
    <Panel className="mb-5 p-5 max-md:p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-bold">Коригування в обліковій програмі</h2>
        <b className="text-sm">{items.filter(item => !item.correction.posting).length} до проведення</b>
      </div>
      <div className="flex max-h-[420px] flex-col gap-2 overflow-y-auto">
        {items.map(({ request, correction }) => (
          <article key={`${request.id}-${correction.id}`} className="record flex flex-col items-start gap-1.5 rounded-lg border border-line p-3 text-sm">
            <p className="flex w-full flex-wrap items-center gap-2">
              <b>{correction.kind}</b> <RequestLink request={request} />
              <span className="ml-auto">
                <Badge tone={correction.posting ? 'green' : 'amber'}>{correction.posting ? 'Проведено' : 'Потрібно коригувати'}</Badge>
              </span>
            </p>
            <p>{correction.detail}</p>
            <p className="text-[13px] text-muted">{correction.reason} · {correction.actor} · {formatDate(correction.date)}</p>
            {isAccountant(role) && !correction.posting && (
              <Button size="sm" variant="primary" onClick={() => dialog.open(<CorrectionForm request={request} correction={correction} />)}>
                Підтвердити коригування
              </Button>
            )}
          </article>
        ))}
      </div>
    </Panel>
  )
}

export default CorrectionsPanel
