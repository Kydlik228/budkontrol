import { useState } from 'react'
import Button from '../components/Button'
import Fold from '../components/Fold'
import { AmountField, SelectField, TextArea } from '../components/TextField'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import { PhotoThumb } from '../files/FileLink'
import LocalPhoto from '../files/LocalPhoto'
import PhotoInput from '../files/PhotoInput'
import { RECEIPT_LIMIT, receiptLabel, requestNo, round, sum } from '../lib/finance'
import { money, today } from '../lib/format'
import { useOffice } from '../office/OfficeContext'
import EditingNotice from '../requests/EditingNotice'
import { requestBody, useOperation } from '../requests/useOperation'
import type { Attachment, ReceiptType, Request } from '../types'
import ReviewNote from './ReviewNote'

interface Row {
  id: string
  amount: string
  photo?: File // нове фото
  saved?: Attachment // фото, яке вже є на сервері
  reading?: boolean
}

interface Props {
  type?: ReceiptType
  request?: Request
  projects: string[]
}

const newRow = (): Row => ({ id: crypto.randomUUID(), amount: '' })

// Відшкодування за чеками: сума та фото кожного чека.
function ReceiptForm({ type, request: r, projects }: Props) {
  const { user } = useOffice()
  const operate = useOperation()
  const [clientId] = useState(() => crypto.randomUUID())
  const [project, setProject] = useState(r?.project ?? projects[0])
  const [description, setDescription] = useState(r?.description ?? '')
  const [rows, setRows] = useState<Row[]>(() =>
    r?.receipts?.map(receipt => ({ ...newRow(), amount: String(receipt.amount), saved: receipt.photo })) ?? [newRow()])

  const receiptType = r ? r.receiptType : type
  const label = receiptLabel({ receiptType })
  const change = (id: string, next: Partial<Row>) =>
    setRows(current => current.map(row => (row.id === id ? { ...row, ...next } : row)))

  const submit = async () => {
    if (rows.some(row => row.reading)) throw new Error('Дочекайтеся завершення обробки фото.')
    const files: File[] = []
    const receiptItems = rows.map((row, index) => {
      const amount = round(Number(row.amount))
      if (!(amount > 0)) throw new Error(`Вкажіть суму чека №${index + 1}.`)
      if (row.photo) return { amount, fileIndex: files.push(row.photo) - 1 }
      if (row.saved) return { amount, photoKey: row.saved.key }
      throw new Error(`Додайте фото чека №${index + 1}.`)
    })
    await operate(
      requestBody(r ? 'editReceipt' : 'newReceipt', r, {
        clientId, project, receiptType, receiptItems, description, due: r?.due ?? today(),
      }),
      { message: 'Чеки передано у ВТВ.', files },
    )
  }

  return (
    <Dialog title={r ? `${label} · №${requestNo(r)}` : label} wide>
      <ActionForm submit={!r ? 'Подати чеки' : r.stage === 'returned' ? 'Подати повторно' : 'Зберегти зміни'} onSubmit={submit}>
        {r && <EditingNotice kind="request" id={r.id} />}
        <p className="rounded-lg bg-[#edf4f9] p-3"><b>{user.name}</b>{user.engineer && ` · ${user.engineer}`}</p>
        <SelectField label="Об’єкт" value={project} onChange={setProject} options={projects} />
        {r && <ReviewNote request={r} />}
        <p className="font-semibold">Вкажіть суму кожного чека та додайте його фото.</p>
        {rows.map((row, index) => (
          <ReceiptRow
            key={row.id}
            number={index + 1}
            row={row}
            requestId={r?.id}
            onChange={next => change(row.id, next)}
            onRemove={rows.length > 1 ? () => setRows(rows.filter(item => item.id !== row.id)) : undefined}
          />
        ))}
        <Button disabled={rows.length >= RECEIPT_LIMIT} onClick={() => setRows([...rows, newRow()])}>＋ Додати чек</Button>
        <p className="flex items-center justify-between gap-3 rounded-lg border border-[#b6d6c9] bg-[#dfede8] p-4 font-bold">
          Усього до відшкодування
          <strong className="text-2xl whitespace-nowrap text-[#17634f] max-md:text-xl">
            {money(sum(rows.map(row => Math.max(0, Number(row.amount) || 0))))}
          </strong>
        </p>
        <Fold title="Коментар (необов’язково)" open={!!description}>
          <TextArea label="Коментар" value={description} onChange={setDescription} />
        </Fold>
        <p className="text-[13px] text-muted">До {RECEIPT_LIMIT} чеків, одне фото на чек; загалом до 30 МБ.</p>
      </ActionForm>
    </Dialog>
  )
}

interface RowProps {
  number: number
  row: Row
  requestId?: number
  onChange: (next: Partial<Row>) => void
  onRemove?: () => void
}

function ReceiptRow({ number, row, requestId, onChange, onRemove }: RowProps) {
  const hasPhoto = !!(row.photo || row.saved)

  return (
    <section className="grid gap-3 rounded-lg border border-line bg-[#f4f7fb] p-3 md:grid-cols-2 md:items-end">
      <div className="flex items-center justify-between gap-2 md:col-span-2">
        <b>Чек №{number}</b>
        <Button size="sm" variant="danger" disabled={!onRemove} onClick={onRemove}>Видалити</Button>
      </div>
      <AmountField label="Сума чека, грн" value={row.amount} onChange={amount => onChange({ amount })} />
      <PhotoInput onAdd={([photo]) => onChange({ photo, saved: undefined })} onReading={reading => onChange({ reading })} />
      <div className={`flex flex-col gap-2 rounded-md p-2.5 text-sm md:col-span-2 ${hasPhoto ? 'bg-[#e0f3e7]' : 'bg-[#fff2d6] text-[#7d5010]'}`}>
        {row.photo && <LocalPhoto file={row.photo} />}
        {row.saved && requestId && <PhotoThumb requestId={requestId} file={row.saved} label="Фото чека" />}
        {hasPhoto
          ? <Button size="sm" variant="danger" className="self-start" onClick={() => onChange({ photo: undefined, saved: undefined })}>Видалити фото</Button>
          : 'Фото ще не додано'}
      </div>
    </section>
  )
}

export default ReceiptForm
