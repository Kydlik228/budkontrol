import Fold from '../components/Fold'
import Notice from '../components/Notice'
import Dialog from '../dialog/Dialog'
import { PhotoThumb } from '../files/FileLink'
import {
  flagSummary, isReceipt, pendingReports, reportEntries, requestNo, workSummary, worksOf,
} from '../lib/finance'
import { formatDate, formatTime, money } from '../lib/format'
import { isPto } from '../lib/permissions'
import { useOffice } from '../office/OfficeContext'
import type { Legacy, Request } from '../types'
import RequestActions from './RequestActions'
import CoreSummary from './CoreSummary'
import ReceiptGallery from './ReceiptGallery'
import ReportEntry, { Documents } from './ReportEntry'
import StatusBadge from './StatusBadge'
import WorkTable from './WorkTable'

// Картка заявки. Бере дані за номером, тому після дії одразу показує новий стан.
function RequestDetails({ id }: { id: number }) {
  const { active } = useOffice()
  const request = active.find(r => r.id === id)

  if (!request) return <Dialog title={`Заявка №${id}`}><p>Заявки більше немає в реєстрі.</p></Dialog>
  return <Dialog title={`Заявка №${requestNo(request)}`}><Content request={request} /></Dialog>
}

function Content({ request: r }: { request: Request }) {
  const { role } = useOffice()
  const flags = flagSummary(r)
  // ВТВ бачить звіти, які чекають рішення, окремо вгорі.
  const review = isPto(role) ? pendingReports(r) : []
  const reports = reportEntries(r).filter(report => !review.includes(report))
  const photos = isReceipt(r) ? [] : (r.attachments ?? []).filter(file => file.imageType)

  return (
    <>
      <div className="flex items-start justify-between gap-3 max-md:flex-wrap">
        <div className="flex flex-col gap-1">
          <h3 className="text-xl leading-tight font-bold">{r.project}</h3>
          <p className="text-[13px] text-muted">{r.person} · {r.team} · {formatDate(r.created)}</p>
          <p className="text-[13px] text-muted">{workSummary(r)}{!isReceipt(r) && ` · Виконавець: ${r.executor || '—'}`}</p>
        </div>
        <StatusBadge request={r} />
      </div>

      <p className="flex flex-wrap gap-x-5 gap-y-2 rounded-lg bg-[#f2f6fa] px-3 py-2.5 text-sm">
        <span>Сума заявки <b className="text-base">{money(r.amount)}</b></span>
        {r.stage === 'approved' && <span>Погоджено <b className="text-base">{money(r.approved)}</b></span>}
      </p>

      <RequestActions request={r} />
      <CoreSummary request={r} />
      {r.legacy && <LegacyNotice legacy={r.legacy} />}
      {r.note && (
        <Notice tone={flags ? 'danger' : 'info'}>
          {flags && <b>{flags}</b>}
          <p className="whitespace-pre-wrap">{r.note}</p>
        </Notice>
      )}

      {photos.length > 0 && (
        <section className="flex flex-col gap-2 rounded-lg border border-line p-3">
          <h3 className="font-bold">Фото заявки</h3>
          <div className="grid grid-cols-[repeat(auto-fill,minmax(140px,1fr))] gap-2">
            {photos.map(photo => <PhotoThumb key={photo.key} requestId={r.id} file={photo} label={photo.name} />)}
          </div>
        </section>
      )}

      {review.length > 0 && (
        <section className="flex flex-col gap-2 rounded-lg border border-[#e2d5f5] bg-[#f7f1ff] p-3">
          <h3 className="font-bold text-[#68449b]">Звіти на погодженні</h3>
          {review.map(report => <ReportEntry key={report.id} requestId={r.id} report={report} />)}
        </section>
      )}

      {isReceipt(r)
        ? <ReceiptGallery request={r} />
        : <Fold title="Перелік робіт" count={`${worksOf(r).length} поз.`} open={!!flags}><WorkTable request={r} /></Fold>}

      <Fold title="Видачі коштів" count={r.payments.length}>
        {!r.payments.length && <NoOperations />}
        {r.payments.map((payment, index) => (
          <article key={index} className="rounded-lg border border-line p-3">
            <p className="flex justify-between gap-3"><span>{formatDate(payment.date)}</span><b>{money(payment.amount)}</b></p>
            <p className="text-[13px] text-muted">{[payment.method, payment.note].filter(Boolean).join(' · ')}</p>
          </article>
        ))}
      </Fold>

      <Fold title="Звіти / розписки" count={reports.length} open={isPto(role) && reports.length > 0}>
        {!reports.length && <NoOperations />}
        {reports.map(report => <ReportEntry key={report.id} requestId={r.id} report={report} />)}
      </Fold>

      {r.refunds.length > 0 && (
        <Fold title="Повернення залишку" count={r.refunds.length}>
          {r.refunds.map((refund, index) => (
            <article key={index} className="rounded-lg border border-line p-3">
              <p className="flex justify-between gap-3"><span>{formatDate(refund.date)}</span><b>{money(refund.amount)}</b></p>
              <p className="text-[13px] text-muted">{refund.note}</p>
            </article>
          ))}
        </Fold>
      )}

      <Fold title="Додаткова інформація">
        <p className="text-muted">Потрібна оплата до {formatDate(r.due)}</p>
        {r.description && <p>{r.description}</p>}
        <Documents requestId={r.id} files={r.attachments} names={r.files} />
      </Fold>

      <Fold title="Історія операцій" count={r.history.length}>
        {r.history.toReversed().map((event, index) => (
          <article key={index} className="rounded-lg border border-line p-3">
            <b>{event.action}</b>
            <p className="text-[13px] text-muted">{event.actor} · {formatTime(event.date)}</p>
          </article>
        ))}
      </Fold>
    </>
  )
}

const NoOperations = () => <p className="text-muted">Немає операцій.</p>

function LegacyNotice({ legacy }: { legacy: Legacy }) {
  return (
    <Notice>
      <b>Історія Excel</b> · Початковий № {legacy.sourceNumber}
      {legacy.missingRequired && ' · У джерелі бракує даних; потрібна звірка.'}
      {!!legacy.reportDifference && ` · Звіт за реєстром: ${money(legacy.sourceReported)}; детальний журнал: ${money(legacy.sourceReportDetailTotal ?? 0)}. Відмінність збережено.`}
    </Notice>
  )
}

export default RequestDetails
