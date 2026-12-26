import { useState } from 'react'
import Fold from '../components/Fold'
import TextField, { SelectField, TextArea } from '../components/TextField'
import ActionForm from '../dialog/ActionForm'
import Dialog from '../dialog/Dialog'
import AttachmentsField from '../files/AttachmentsField'
import { PhotoThumb } from '../files/FileLink'
import { useAttachments } from '../files/useAttachments'
import { formatDate, today } from '../lib/format'
import { useOffice } from '../office/OfficeContext'
import EditingNotice from '../requests/EditingNotice'
import { requestBody, useOperation } from '../requests/useOperation'
import WorkEditor from '../requests/WorkEditor'
import { parseWorks, toWorkRows } from '../requests/works'
import type { Request } from '../types'
import ReviewNote from './ReviewNote'

interface Props {
  request?: Request
  projects: string[]
}

// Заявка на роботи: нова або та, яку ще не погоджено.
function WorkForm({ request: r, projects }: Props) {
  const { user } = useOffice()
  const operate = useOperation()
  const attachments = useAttachments()
  const [clientId] = useState(() => crypto.randomUUID()) // щоб повторне надсилання не створило другу заявку
  const [project, setProject] = useState(r?.project ?? projects[0])
  const [executor, setExecutor] = useState(r?.executor ?? '')
  const [rows, setRows] = useState(() => toWorkRows(r))
  const [due, setDue] = useState(r?.due ?? today())
  const [description, setDescription] = useState(r?.description ?? '')
  const [removed, setRemoved] = useState<string[]>([])

  const returned = r?.stage === 'returned'
  const photos = (r?.attachments ?? []).filter(file => file.imageType)
  const title = !r ? 'Нова заявка на роботи' : `${returned ? 'Доопрацювання' : 'Редагування'} заявки №${r.id}`

  const submit = async () => {
    const workItems = parseWorks(rows)
    if (!executor.trim()) throw new Error('Вкажіть виконавця.')
    await operate(
      requestBody(r ? 'edit' : 'new', r, {
        clientId, project, executor: executor.trim(), workItems, removePhotos: removed, description, due,
      }),
      { message: 'Заявку передано на погодження ВТВ.', files: attachments.getFiles() },
    )
  }
  const toggleRemoved = (key: string) =>
    setRemoved(current => (current.includes(key) ? current.filter(item => item !== key) : [...current, key]))

  return (
    <Dialog title={title} wide>
      <ActionForm submit={!r ? 'Подати заявку' : returned ? 'Подати повторно' : 'Зберегти зміни'} onSubmit={submit}>
        {r && <EditingNotice kind="request" id={r.id} />}
        <dl className="grid grid-cols-2 gap-3 rounded-lg bg-brand-soft p-3.5 lg:grid-cols-4">
          <Info label="№ заявки" value={r ? `№${r.id}` : 'Присвоюється сервером'} />
          <Info label="ПІБ виконроба" value={user.name} />
          <Info label="Дата подання" value={formatDate(r?.created ?? today())} />
          <Info label="Головний інженер" value={user.engineer || r?.team || '—'} />
        </dl>
        <div className="grid gap-4 md:grid-cols-2">
          <SelectField label="Об’єкт" value={project} onChange={setProject} options={projects} />
          <TextField label="Виконавець" value={executor} onChange={setExecutor} required maxLength={100} placeholder="ПІБ або назва бригади" />
        </div>
        {r && <ReviewNote request={r} />}
        {photos.length > 0 && (
          <section className="flex flex-col gap-2 rounded-lg border border-line p-3">
            <h3 className="font-bold">Фото заявки</h3>
            <div className="grid grid-cols-[repeat(auto-fill,minmax(140px,1fr))] gap-2">
              {photos.map(photo => (
                <div key={photo.key} className={removed.includes(photo.key) ? 'opacity-40' : ''}>
                  <PhotoThumb requestId={r!.id} file={photo} label={photo.name} />
                  <label className="flex min-h-11 items-center gap-2 text-sm text-danger">
                    <input type="checkbox" checked={removed.includes(photo.key)} onChange={() => toggleRemoved(photo.key)} className="size-4" />
                    Видалити фото
                  </label>
                </div>
              ))}
            </div>
            <p className="text-[13px] text-muted">Позначені фото буде вилучено після збереження.</p>
          </section>
        )}
        <WorkEditor rows={rows} onChange={setRows} request={r} />
        <Fold title="Додаткова інформація (необов’язково)" open={!!r}>
          <TextField label="Необхідна дата оплати" type="date" value={due} onChange={setDue} required />
          <TextArea label="Додатковий коментар" value={description} onChange={setDescription} />
          <AttachmentsField attachments={attachments} />
        </Fold>
      </ActionForm>
    </Dialog>
  )
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-[#466459]">{label}</dt>
      <dd className="font-bold break-words">{value}</dd>
    </div>
  )
}

export default WorkForm
