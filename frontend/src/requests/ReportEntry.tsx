import type { ReactNode } from 'react'
import Badge from '../components/Badge'
import type { Tone } from '../components/Badge'
import FileLink from '../files/FileLink'
import { formatDate, money } from '../lib/format'
import type { Attachment, Report } from '../types'

const STATES: Record<Report['state'], { label: string; tone: Tone }> = {
  accepted: { label: 'Погоджено', tone: 'green' },
  rejected: { label: 'На доопрацюванні', tone: 'red' },
  pending: { label: 'На перевірці', tone: 'violet' },
  moved: { label: 'Перенесено', tone: 'blue' },
}

interface Props {
  requestId: number
  report: Report
  children?: ReactNode // кнопки дій
}

function ReportEntry({ requestId, report, children }: Props) {
  const state = STATES[report.state]

  return (
    <article className="flex flex-col gap-2 rounded-lg border border-line bg-white p-3 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <b className="mr-auto text-base">{money(report.amount)}</b>
        <Badge tone={state.tone}>{state.label}</Badge>
        {report.state === 'accepted' && (
          <Badge tone={report.posting ? 'green' : 'amber'}>Облік: {report.posting ? 'проведено' : 'очікує'}</Badge>
        )}
      </div>
      <p>{report.note || '—'}</p>
      <p className="text-[13px] text-muted">
        Подано {formatDate(report.date)}{report.review && ` · Рішення ${formatDate(report.review)}`}
      </p>
      <Documents requestId={requestId} files={report.attachments} names={report.files} />
      {report.comment && <p>{report.comment}</p>}
      {children}
    </article>
  )
}

export function Documents({ requestId, files, names }: { requestId: number; files?: Attachment[]; names: string[] }) {
  if (files?.length) {
    return (
      <div className="flex flex-wrap gap-2">
        {files.map(file => <FileLink key={file.key} requestId={requestId} file={file} />)}
      </div>
    )
  }
  // У старих записів лишилися тільки назви файлів.
  return names.length ? <p className="text-[13px] text-muted">Документи: {names.join(', ')}</p> : null
}

export default ReportEntry
