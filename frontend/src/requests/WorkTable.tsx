import { isFlagged, lineAmount, worksOf } from '../lib/finance'
import { formatQuantity, money } from '../lib/format'
import type { Request } from '../types'

const formatMoney = (value: number | null) => (value === null ? '—' : money(value))

function WorkTable({ request }: { request: Request }) {
  return (
    <div className="overflow-x-auto">
      <table className="data-table">
        <thead>
          <tr><th>№</th><th>Назва роботи</th><th>Од. виміру</th><th>Кількість</th><th>Ціна за од.</th><th>Сума</th></tr>
        </thead>
        <tbody>
          {worksOf(request).map((work, index) => {
            const flagged = isFlagged(request, index)
            return (
              <tr key={index} className={flagged ? 'bg-[#ffebed]! text-[#902c37]' : ''}>
                <td>{index + 1}</td>
                <td className="min-w-36">
                  {work.title}
                  {flagged && <p className="text-xs font-bold text-danger">Зауваження ВТВ</p>}
                </td>
                <td>{work.unit || '—'}</td>
                <td className="whitespace-nowrap">{formatQuantity(work.quantity)}</td>
                <td className="whitespace-nowrap">{formatMoney(work.price)}</td>
                <td className="whitespace-nowrap">{formatMoney(lineAmount(work))}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

export default WorkTable
