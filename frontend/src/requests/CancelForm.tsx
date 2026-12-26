import { useState } from 'react'
import Notice from '../components/Notice'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { paid, reported, requestNo } from '../lib/finance'
import { money } from '../lib/format'
import type { Request } from '../types'
import EditingNotice from './EditingNotice'
import RequestSummary from './RequestSummary'
import { requestBody, useOperation } from './useOperation'

function CancelForm({ request: r }: { request: Request }) {
  const operate = useOperation()
  const [confirmed, setConfirmed] = useState(false)

  return (
    <Dialog title={`Видалити заявку №${requestNo(r)}`}>
      <ActionForm
        danger
        submit="Перемістити до кошика"
        onSubmit={() => operate(requestBody('cancelRequest', r, { confirmed }), { message: 'Заявку переміщено до кошика.', closeAll: true })}
      >
        <EditingNotice kind="request" id={r.id} />
        <RequestSummary request={r} />
        <p>
          Заявка зникне з робочого реєстру та черги ВТВ. Відновити її можна протягом 7 діб. Історія операцій збережеться.
        </p>
        {r.stage === 'approved' && (
          <Notice tone="warning">
            <b>Заявку вже погоджено.</b> Видачі: {money(paid(r))}. Звіти: {money(reported(r))}. Заявка зникне з робочих
            підсумків. Видалення не скасовує платежів чи проведень в обліковій програмі.
          </Notice>
        )}
        <label className="flex min-h-11 items-center gap-3">
          <input type="checkbox" required checked={confirmed} onChange={event => setConfirmed(event.target.checked)} className="size-5 shrink-0 accent-danger" />
          Підтверджую видалення заявки №{requestNo(r)}
        </label>
      </ActionForm>
    </Dialog>
  )
}

export default CancelForm
