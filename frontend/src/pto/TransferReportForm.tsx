import { useState } from 'react'
import Button from '../components/Button'
import Notice from '../components/Notice'
import { AmountField, SelectField, TextArea } from '../components/TextField'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { isReceipt, requestNo, round, sum, workSummary } from '../lib/finance'
import { formatDate, money } from '../lib/format'
import { useOffice } from '../office/OfficeContext'
import EditingNotice from '../requests/EditingNotice'
import { requestBody, useOperation } from '../requests/useOperation'
import type { Report, Request } from '../types'

const MAX_TARGETS = 10
const EMPTY = { id: '', amount: '' }

// Переносить звіт, поданий не до тієї заявки. Суму можна розділити між кількома.
function TransferReportForm({ request, report }: { request: Request; report: Report }) {
  const { active } = useOffice()
  const operate = useOperation()
  // Список із моменту відкриття форми: його версії надсилаємо на сервер.
  const [candidates] = useState(() => active
    .filter(r => r.id !== request.id && !isReceipt(r) && r.stage === 'approved' && !r.legacy?.missingRequired)
    .sort((a, b) => Number(a.person !== request.person) - Number(b.person !== request.person) || b.id - a.id))
  const [rows, setRows] = useState([EMPTY, EMPTY])
  const [crossForeman, setCrossForeman] = useState(false)
  const [reason, setReason] = useState('')

  const options = [
    { value: '', label: 'Не вибрано' },
    ...candidates.map(r => ({ value: String(r.id), label: `№${requestNo(r)} · ${r.person} · ${r.project} · ${workSummary(r)}` })),
  ]
  const change = (index: number, next: Partial<typeof EMPTY>) =>
    setRows(rows.map((row, i) => (i === index ? { ...row, ...next } : row)))

  const submit = async () => {
    const targets = rows.filter(row => row.id || row.amount).map(row => {
      const target = candidates.find(r => String(r.id) === row.id)
      const amount = Number(row.amount)
      if (!target || !(amount > 0)) throw new Error('Заповніть заявку та суму.')
      return { id: target.id, version: target.version, amount }
    })
    if (sum(targets.map(target => target.amount)) !== round(report.amount)) {
      throw new Error(`Розподіл має точно дорівнювати ${money(report.amount)}`)
    }
    await operate(
      requestBody('transferReport', request, { reportId: report.id, targets, reason, crossForeman }),
      { message: 'Розписку перенесено. Бухгалтерію повідомлено.' },
    )
  }

  return (
    <Dialog title={`Перенести розписку · №${requestNo(request)}`} wide>
      <ActionForm submit="Перенести" onSubmit={submit}>
        <EditingNotice kind="request" id={request.id} />
        <Notice>
          <b>Сума: {money(report.amount)}</b> · Дата {formatDate(report.date)}
          <p>
            Розподіліть повну суму між однією або кількома заявками. Бухгалтерія отримає завдання на коригування в
            обліковій програмі.
          </p>
        </Notice>
        {!candidates.length && <Notice tone="warning">Немає інших погоджених заявок.</Notice>}
        {rows.map((row, index) => (
          <div key={index} className="grid gap-3 rounded-lg border border-line p-3 md:grid-cols-[1fr_200px]">
            <SelectField label={`Заявка ${index + 1}`} value={row.id} onChange={id => change(index, { id })} options={options} />
            <AmountField label="Сума, грн" value={row.amount} onChange={amount => change(index, { amount })} required={false} />
          </div>
        ))}
        <Button className="self-start" size="sm" disabled={rows.length >= MAX_TARGETS} onClick={() => setRows([...rows, EMPTY])}>
          ＋ Додати заявку
        </Button>
        <label className="flex min-h-11 items-center gap-3">
          <input type="checkbox" checked={crossForeman} onChange={event => setCrossForeman(event.target.checked)} className="size-5 accent-brand" />
          Дозволяю перенести документи до іншого виконроба
        </label>
        <TextArea label="Причина перенесення" value={reason} onChange={setReason} required />
      </ActionForm>
    </Dialog>
  )
}

export default TransferReportForm
