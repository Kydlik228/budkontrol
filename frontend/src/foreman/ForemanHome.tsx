import { Link } from 'react-router-dom'
import { buttonClass } from '../components/buttonClass'
import Panel from '../components/Panel'
import { outstanding, statusOf, sum } from '../lib/finance'
import { money } from '../lib/format'
import { canReport } from '../lib/permissions'
import { count } from '../lib/plural'
import { useOffice } from '../office/OfficeContext'
import type { ReceiptType } from '../types'
import ForemanCards from './ForemanCards'
import { useRequestForms } from './useRequestForms'

const RECEIPT_TILES: { type: ReceiptType; title: string; color: string }[] = [
  { type: 'materials', title: 'Матеріали', color: 'border-[#d6b475] bg-[#fff8e9] text-[#68480e]' },
  { type: 'car', title: 'Заправлення авто', color: 'border-[#8bb4d4] bg-[#eff7ff] text-[#225982]' },
  { type: 'generator', title: 'Генератор', color: 'border-[#b8abd8] bg-[#f6f1ff] text-[#5a4785]' },
]

const tileClass = 'grid min-h-20 grid-cols-[44px_1fr] items-center gap-x-3 rounded-xl border p-4 text-left shadow-sm hover:brightness-[.97] md:min-h-36 md:grid-cols-1 md:content-start md:gap-y-2 md:p-5'
const plainTile = `${tileClass} border-line bg-white text-[#203647]`

function ForemanHome() {
  const { active, role, user } = useOffice()
  const forms = useRequestForms()
  const own = active.filter(r => r.own)
  const returned = own.filter(r => r.stage === 'returned')
  const recent = active.filter(r => statusOf(r) !== 'closed').sort((a, b) => b.id - a.id).slice(0, 3)
  const reportable = active.filter(r => canReport(role, r)).length

  return (
    <div className="flex flex-col gap-5">
      <section className="flex items-center justify-between gap-5 rounded-2xl border border-[#cde2d9] bg-[#e5f1ee] p-6 max-md:flex-col max-md:items-stretch max-md:p-4">
        <div className="text-[#315d52]">
          <p>Кабінет виконроба</p>
          <h1 className="my-1.5 text-3xl font-bold text-ink max-md:text-2xl">Вітаємо, {user.name.split(' ')[0]}!</h1>
          <p>Оберіть, що потрібно зробити.</p>
        </div>
        <div className="min-w-56 rounded-xl border border-[#cee2d9] bg-white p-4">
          <p className="text-sm text-[#516c62]">Потрібно відзвітувати</p>
          <strong className="text-3xl text-[#146b55]">{money(sum(own.map(outstanding)))}</strong>
          <p className="text-[13px] text-muted">За всіма вашими заявками</p>
        </div>
      </section>

      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        <button type="button" onClick={forms.createWork} className={`${tileClass} border-brand bg-brand text-white`}>
          <Tile icon="＋" title="Подати заявку" text="Тільки роботи" />
        </button>
        {RECEIPT_TILES.map(({ type, title, color }) => (
          <button key={type} type="button" onClick={() => forms.createReceipt(type)} className={`${tileClass} ${color}`}>
            <Tile icon="₴" title={title} text="Відшкодування за чеками" />
          </button>
        ))}
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        <Link to="/reports" className={plainTile}>
          <Tile icon="✓" title="Відзвітуватися по заявці" text={`${count(reportable, 'заявка доступна', 'заявки доступні', 'заявок доступно')} для звітування`} />
        </Link>
        <Link to="/requests" className={plainTile}>
          <Tile icon="▤" title={user.tester ? 'Спільні тестові заявки' : 'Мої заявки'} text="Перевірити статус та оплату" />
        </Link>
      </div>

      {returned.length > 0 && (
        <Panel className="border-[#e9c9ae] bg-[#fffaf4]! p-5 max-md:p-3">
          <h2 className="mb-3 text-lg font-bold">Потрібно виправити</h2>
          <ForemanCards requests={returned} />
        </Panel>
      )}
      <Panel className="p-5 max-md:p-3">
        <div className="mb-3 flex items-center justify-between gap-3">
          <h2 className="text-lg font-bold">Останні заявки</h2>
          <Link to="/requests" className={buttonClass('default', 'sm')}>Всі заявки</Link>
        </div>
        {recent.length ? <ForemanCards requests={recent} /> : <p className="text-muted">Заявок ще немає.</p>}
      </Panel>
    </div>
  )
}

function Tile({ icon, title, text }: { icon: string; title: string; text: string }) {
  return (
    <>
      <span aria-hidden="true" className="row-span-2 grid size-11 place-items-center rounded-lg bg-[#1b7f6533] text-2xl font-semibold md:size-9">{icon}</span>
      <strong className="text-lg leading-tight">{title}</strong>
      <span className="text-sm opacity-90">{text}</span>
    </>
  )
}

export default ForemanHome
