import PageHeading from '../components/PageHeading'
import Panel from '../components/Panel'
import ForemanHome from '../foreman/ForemanHome'
import { due, outstanding, paid, pendingReports, statusOf, sum } from '../lib/finance'
import { money } from '../lib/format'
import { isForeman } from '../lib/permissions'
import { useOffice } from '../office/OfficeContext'
import { MEASURES } from '../requests/measures'
import Registry from '../requests/Registry'
import type { Role } from '../types'

const HEADINGS: Record<Exclude<Role, 'foreman'>, [title: string, description: string]> = {
  administrator: ['Робочі заявки', 'Заявки, об’єкти, оплати та працівники'],
  manager: ['Фінансовий контроль', 'Загальний стан фінансів та заявок по об’єктах'],
  pto: ['Кабінет ВТВ', 'Перевірка заявок і звітів виконробів'],
  accountant: ['Кабінет бухгалтерії', 'Контроль фактичних видач і залишків до оплати'],
  engineerS: ['Головний інженер · Саша', 'Заявки вашої команди та об’єкти'],
  engineerO: ['Головний інженер · Олег Шалун', 'Заявки вашої команди та об’єкти'],
}

function DashboardPage() {
  const { role } = useOffice()
  return isForeman(role) ? <ForemanHome /> : <OfficeDashboard />
}

function OfficeDashboard() {
  const { active, role } = useOffice()
  const [title, description] = HEADINGS[role as keyof typeof HEADINGS]

  return (
    <>
      <PageHeading title={title} description={description} />
      <div className="mb-6 grid grid-cols-2 gap-4 max-md:gap-2 xl:grid-cols-4">
        {MEASURES.map(measure => (
          <div key={measure.label} className={`rounded-xl border border-t-[3px] border-line border-t-current p-5 max-md:p-3 ${measure.color}`}>
            <p className="text-[15px] font-medium">{measure.label}</p>
            <p className="my-2 text-[clamp(18px,2.1vw,30px)] leading-tight font-bold">{money(sum(active.map(measure.value)))}</p>
            <p className="text-[13px]">{measure.hint}</p>
          </div>
        ))}
      </div>
      <div className="mb-6 grid gap-4 lg:grid-cols-[1.35fr_1fr]">
        <ProjectBars />
        <WorkState />
      </div>
      <Registry title="Загальний реєстр заявок" requests={active.filter(r => statusOf(r) !== 'closed')} />
    </>
  )
}

function ProjectBars() {
  const { active, projects } = useOffice()
  const rows = projects.map(({ name }) => {
    const items = active.filter(r => r.project === name)
    const received = sum(items.map(paid))
    const open = sum(items.map(outstanding))
    return { name, received, open, closed: received - open }
  })
  const max = Math.max(1, ...rows.map(row => row.received))

  return (
    <Panel className="p-5">
      <h2 className="text-lg font-bold">Фінанси по об’єктах</h2>
      <p className="text-sm text-muted">Отримано та залишок до звітування</p>
      {rows.map(row => (
        <div key={row.name} className="my-4 text-sm">
          <p className="mb-2 flex justify-between gap-2"><span>{row.name}</span><b>{money(row.received)}</b></p>
          <div className="flex h-3 overflow-hidden rounded bg-[#eaf0f3]">
            <i className="bg-[#267c70]" style={{ width: `${(row.closed / max) * 100}%` }} />
            <i className="bg-[#dcab55]" style={{ width: `${(row.open / max) * 100}%` }} />
          </div>
        </div>
      ))}
      <p className="flex flex-wrap gap-3 text-xs text-muted">
        <span><i className="mr-1.5 inline-block size-2.5 rounded-xs bg-[#267c70]" />Закрито</span>
        <span><i className="mr-1.5 inline-block size-2.5 rounded-xs bg-[#dcab55]" />Треба відзвітувати</span>
      </p>
    </Panel>
  )
}

function WorkState() {
  const { active } = useOffice()
  const rows = [
    { icon: '▤', label: 'На погодженні', value: active.filter(r => r.stage === 'new').length },
    { icon: '₴', label: 'До оплати', value: money(sum(active.map(due))) },
    { icon: '◷', label: 'Звіти на перевірці', value: active.flatMap(pendingReports).length },
  ]

  return (
    <Panel className="p-5">
      <h2 className="text-lg font-bold">Стан роботи</h2>
      <p className="mb-2 text-sm text-muted">Поточні завдання та контроль</p>
      {rows.map(row => (
        <p key={row.label} className="flex items-center gap-3 border-b border-line py-3 last:border-0">
          <span aria-hidden="true" className="grid size-9 place-items-center rounded-lg bg-[#ecf1f8] text-[#4e6882]">{row.icon}</span>
          {row.label}
          <b className="ml-auto text-lg">{row.value}</b>
        </p>
      ))}
    </Panel>
  )
}

export default DashboardPage
