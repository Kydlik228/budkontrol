import { useState } from 'react'
import Notice from '../components/Notice'
import TextField, { AmountField, SelectField, TextArea } from '../components/TextField'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import FileLink from '../files/FileLink'
import { RECEIPT_TYPES, isReceipt, requestNo } from '../lib/finance'
import { useOffice } from '../office/OfficeContext'
import EditingNotice from '../requests/EditingNotice'
import { requestBody, useOperation } from '../requests/useOperation'
import WorkEditor from '../requests/WorkEditor'
import { parseWorks, toWorkRows } from '../requests/works'
import type { Request } from '../types'

const RECEIPT_OPTIONS = Object.entries(RECEIPT_TYPES).map(([value, label]) => ({ value, label }))

// ВТВ виправляє заявку на будь-якому етапі, а попередні дані лишаються в історії.
function PtoEditForm({ request: r }: { request: Request }) {
  const { projects, members = [] } = useOffice()
  const operate = useOperation()
  const receipt = isReceipt(r)
  // Заявки з Excel мають лише загальну суму, без переліку робіт.
  const totalOnly = !receipt && !!r.legacy && !r.workItems?.length

  const [fields, setFields] = useState({
    project: r.project,
    person: r.person,
    created: r.created.slice(0, 10),
    due: r.due ?? '',
    executor: r.executor ?? '',
    description: r.description ?? '',
    note: r.note ?? '',
    reason: '',
    approved: String(r.approved),
    title: r.title,
    amount: String(r.amount),
    receiptType: r.receiptType ?? 'materials',
  })
  const [works, setWorks] = useState(() => toWorkRows(r))
  const [receipts, setReceipts] = useState(() =>
    (r.receipts ?? []).map(item => ({ amount: String(item.amount), note: item.note ?? '', photo: item.photo })))

  const bind = (name: keyof typeof fields) => ({
    value: fields[name],
    onChange: (value: string) => setFields(current => ({ ...current, [name]: value })),
  })
  const changeReceipt = (index: number, next: { amount?: string; note?: string }) =>
    setReceipts(receipts.map((item, i) => (i === index ? { ...item, ...next } : item)))

  const content = () => {
    if (receipt) {
      return { receiptType: fields.receiptType, receipts: receipts.map(({ amount, note }) => ({ amount: Number(amount), note })) }
    }
    if (totalOnly) return { title: fields.title, amount: Number(fields.amount) }
    return { workItems: parseWorks(works) }
  }
  const submit = async () => {
    const { project, person, created, due, executor, description, note, reason, approved } = fields
    await operate(
      requestBody('ptoEdit', r, {
        project, person, created, due, executor, description, note, reason, approved: Number(approved), ...content(),
      }),
      { message: 'Зміни збережено.' },
    )
  }

  const foremen = members.filter(member => member.role === 'foreman' && member.active).map(member => member.name)

  return (
    <Dialog title={`Редагування №${requestNo(r)}`} wide>
      <ActionForm submit="Зберегти зміни" onSubmit={submit}>
        <EditingNotice kind="request" id={r.id} />
        <Notice>
          Зміни зберігаються в історії. Для погоджених заявок бухгалтерія отримає завдання на звірку в обліковій програмі.
        </Notice>
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          <SelectField label="Об’єкт" options={[...new Set([r.project, ...projects.map(item => item.name)])]} {...bind('project')} />
          <SelectField label="Виконроб" options={[...new Set([r.person, ...foremen])]} {...bind('person')} />
          <TextField label="Виконавець" {...bind('executor')} />
          <TextField label="Дата заявки" type="date" {...bind('created')} />
          <TextField label="Потрібна оплата до" type="date" {...bind('due')} />
          {receipt && <SelectField label="Категорія" options={RECEIPT_OPTIONS} {...bind('receiptType')} />}
        </div>
        {receipt && receipts.map((item, index) => (
          <section key={item.photo.key} className="grid items-end gap-3 rounded-lg border border-line p-3 md:grid-cols-2">
            <div className="flex items-center gap-3 md:col-span-2"><b>Чек {index + 1}</b><FileLink requestId={r.id} file={item.photo} /></div>
            <AmountField label="Сума, грн" value={item.amount} onChange={amount => changeReceipt(index, { amount })} />
            <TextField label="Примітка" value={item.note} onChange={note => changeReceipt(index, { note })} />
          </section>
        ))}
        {totalOnly && (
          <div className="grid gap-4 md:grid-cols-2">
            <TextField label="Назва робіт" required {...bind('title')} />
            <AmountField label="Сума заявки" {...bind('amount')} />
          </div>
        )}
        {!receipt && !totalOnly && <WorkEditor rows={works} onChange={setWorks} request={r} />}
        {r.stage === 'approved' && !receipt && <AmountField label="Погоджена сума" {...bind('approved')} />}
        <TextArea label="Опис" {...bind('description')} />
        <TextArea label="Примітка ВТВ" {...bind('note')} />
        <TextArea label="Причина виправлення" required {...bind('reason')} />
      </ActionForm>
    </Dialog>
  )
}

export default PtoEditForm
