import { lineAmount, worksOf } from '../lib/finance'
import { formatQuantity, money } from '../lib/format'
import type { Request } from '../types'

interface Props {
  request: Request
  flags: number[]
  onChange: (flags: number[]) => void
}

// Рядки робіт, яких стосується коментар ВТВ.
function WorkFlagsPicker({ request, flags, onChange }: Props) {
  const works = worksOf(request)
  if (!works.length) return null

  const toggle = (number: number) =>
    onChange(flags.includes(number) ? flags.filter(item => item !== number) : [...flags, number].sort((a, b) => a - b))

  return (
    <fieldset className="rounded-lg border border-line p-3">
      <legend className="px-1 font-bold">Роботи з зауваженнями</legend>
      <p className="mb-2 text-[13px] text-muted">Позначте рядки, яких стосується коментар. Інші залишаться без виділення.</p>
      {works.map((work, index) => {
        const amount = lineAmount(work)
        const checked = flags.includes(index + 1)
        return (
          <label key={index} className={`flex items-center gap-3 rounded-md border-b border-line p-2.5 last:border-0 ${checked ? 'bg-[#ffebed]' : ''}`}>
            <input type="checkbox" checked={checked} onChange={() => toggle(index + 1)} className="size-5 shrink-0 accent-danger" />
            <span className="min-w-0 flex-1">
              <b className="break-words">№{index + 1} · {work.title}</b>
              <span className="block text-[13px] text-muted">
                {formatQuantity(work.quantity)} {work.unit}{work.price !== null && ` × ${money(work.price)}`}
              </span>
            </span>
            <strong className="whitespace-nowrap">{amount === null ? '—' : money(amount)}</strong>
          </label>
        )
      })}
    </fieldset>
  )
}

export default WorkFlagsPicker
