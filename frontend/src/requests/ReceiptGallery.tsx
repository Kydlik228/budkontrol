import Notice from '../components/Notice'
import { PhotoThumb } from '../files/FileLink'
import { isReceipt, receiptLabel } from '../lib/finance'
import { money } from '../lib/format'
import { countReceipts } from '../lib/plural'
import { isForeman } from '../lib/permissions'
import { useOffice } from '../office/OfficeContext'
import type { Request } from '../types'

function ReceiptGallery({ request }: { request: Request }) {
  const receipts = request.receipts ?? []

  return (
    <section className="flex flex-col gap-3 rounded-lg border border-line p-3">
      <DuplicateWarning request={request} />
      <div className="flex items-center justify-between gap-2">
        <h3 className="font-bold">{receiptLabel(request)} · {countReceipts(receipts.length)}</h3>
        <b className="text-lg whitespace-nowrap text-[#17634f]">{money(request.amount)}</b>
      </div>
      <div className="grid grid-cols-[repeat(auto-fill,minmax(140px,1fr))] gap-2">
        {receipts.map((receipt, index) => (
          <article key={receipt.photo.key} className="overflow-hidden rounded-lg border border-line bg-[#f7f9fc]">
            <p className="flex flex-col p-2.5">
              <span className="text-[13px] text-muted">Чек №{index + 1}</span>
              <strong className="text-[17px]">{money(receipt.amount)}</strong>
              {receipt.note && <span className="text-[13px]">{receipt.note}</span>}
            </p>
            <PhotoThumb requestId={request.id} file={receipt.photo} label={`Переглянути чек №${index + 1}`} />
          </article>
        ))}
      </div>
    </section>
  )
}

// Однакове фото в різних заявках: чек могли подати двічі.
export function DuplicateWarning({ request }: { request: Request }) {
  const { active, role } = useOffice()
  if (isForeman(role) || !isReceipt(request)) return null

  const digests = (r: Request) => (r.receipts ?? []).map(receipt => receipt.photo.digest).filter(Boolean)
  const own = new Set(digests(request))
  const matches = active.filter(r =>
    r.id !== request.id && isReceipt(r) && r.stage !== 'returned' && digests(r).some(digest => own.has(digest)))
  if (!matches.length) return null

  return (
    <Notice tone="warning">
      Однакове фото є також у заявках {matches.map(r => `№${r.id}`).join(', ')}. Перевірте, чи чек не відшкодовано двічі.
    </Notice>
  )
}

export default ReceiptGallery
