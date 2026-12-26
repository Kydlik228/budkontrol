import type { InputHTMLAttributes } from 'react'
import Button from '../components/Button'
import { fieldClass } from '../components/fieldClass'
import { WORK_LIMIT, isFlagged, sum } from '../lib/finance'
import { money } from '../lib/format'
import type { Request } from '../types'
import { EMPTY_WORK, rowAmount } from './works'
import type { WorkRow } from './works'

const UNITS = ['м²', 'м³', 'м.п.', 'м', 'шт.', 'год.', 'днів', 'зміна', 'комплект']
const COLUMNS = 'lg:grid-cols-[24px_minmax(0,1fr)_100px_100px_130px_120px]'

interface Props {
  rows: WorkRow[]
  onChange: (rows: WorkRow[]) => void
  request?: Request // щоб виділити рядки із зауваженнями ВТВ
}

function WorkEditor({ rows, onChange, request }: Props) {
  const change = (index: number, next: Partial<WorkRow>) =>
    onChange(rows.map((row, i) => (i === index ? { ...row, ...next } : row)))

  return (
    <section>
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-lg font-bold">Перелік робіт</h3>
        <span className="text-sm font-semibold text-brand">{rows.length} із {WORK_LIMIT}</span>
      </div>
      <p className="mt-1 mb-3 text-[13px] text-muted">Вкажіть роботи на об’єкті. Суми розраховуються автоматично.</p>
      <datalist id="work-units">{UNITS.map(unit => <option key={unit} value={unit} />)}</datalist>

      <div aria-hidden="true" className={`hidden gap-2 rounded-t-lg bg-[#e8f0f3] px-2 py-2.5 text-[13px] font-semibold text-[#41566a] lg:grid ${COLUMNS}`}>
        <span>№</span><span>Найменування робіт</span><span>Од. виміру</span><span>Кількість</span><span>Ціна за од., грн</span><span>Сума, грн</span>
      </div>
      {rows.map((row, index) => {
        const number = index + 1
        const flagged = isFlagged(request, index)
        return (
          <div
            key={index}
            className={`grid grid-cols-2 items-end gap-2 border-b border-line px-2 py-2.5 lg:items-center ${COLUMNS} ${flagged ? 'rounded-lg border border-l-4 border-[#d57b85] bg-[#ffebed]' : ''}`}
          >
            <span className={`text-sm max-lg:col-span-2 max-lg:font-bold ${flagged ? 'font-bold text-danger' : 'text-muted'}`}>
              <span className="lg:hidden">Робота </span>{number}
              {flagged && <span className="lg:sr-only"> · Зауваження ВТВ</span>}
            </span>
            <Cell label="Назва роботи" number={number} className="max-lg:col-span-2" value={row.title} maxLength={160}
              placeholder="Наприклад, штукатурення стін" onValue={title => change(index, { title })} autoFocus={index > 0 && row === EMPTY_WORK} />
            <Cell label="Одиниця виміру" number={number} value={row.unit} maxLength={30} list="work-units" placeholder="м²" onValue={unit => change(index, { unit })} />
            <Cell label="Кількість" number={number} value={row.quantity} type="number" min="0.000001" step="any" inputMode="decimal"
              placeholder="0" onValue={quantity => change(index, { quantity })} />
            <Cell label="Ціна за одиницю" number={number} value={row.price} type="number" min="0" step="0.01" inputMode="decimal"
              placeholder="0.00" onValue={price => change(index, { price })} />
            <output className="flex min-h-11 items-center justify-end rounded-md bg-brand-soft px-2 text-sm font-bold break-all text-[#176b57]">
              {money(rowAmount(row))}
            </output>
          </div>
        )
      })}
      {rows.length < WORK_LIMIT && (
        <Button className="my-3 w-full" onClick={() => onChange([...rows, EMPTY_WORK])}>＋ Додати роботу</Button>
      )}
      <p className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-[#dceee7] px-4 py-3.5 font-bold text-[#235a4a]">
        Загальна сума заявки <output className="text-2xl max-md:text-xl">{money(sum(rows.map(rowAmount)))}</output>
      </p>
    </section>
  )
}

interface CellProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string
  number: number
  onValue: (value: string) => void
}

function Cell({ label, number, onValue, className = '', ...props }: CellProps) {
  return (
    <label className={`min-w-0 ${className}`}>
      <span aria-hidden="true" className="mb-1 block text-xs font-semibold text-muted lg:hidden">{label}</span>
      <input aria-label={`${label} ${number}`} onChange={event => onValue(event.target.value)} className={fieldClass} {...props} />
    </label>
  )
}

export default WorkEditor
