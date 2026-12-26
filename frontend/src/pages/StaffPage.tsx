import { useState } from 'react'
import Badge from '../components/Badge'
import Button from '../components/Button'
import Empty from '../components/Empty'
import { fieldClass } from '../components/fieldClass'
import PageHeading from '../components/PageHeading'
import Panel from '../components/Panel'
import { useDialog } from '../dialog/DialogContext'
import { useOffice } from '../office/OfficeContext'
import AccessForm from '../staff/AccessForm'
import { staffRoleLabel } from '../staff/labels'
import NewStaffForm from '../staff/NewStaffForm'
import StaffLoginForm from '../staff/StaffLoginForm'
import type { StaffPerson } from '../types'

function StaffPage() {
  const { staff = [] } = useOffice()
  const dialog = useDialog()
  const [query, setQuery] = useState('')

  const text = query.trim().toLowerCase()
  const people = staff
    .filter(person => !text || `${person.name} ${person.login} ${staffRoleLabel(person.role)}`.toLowerCase().includes(text))
    // Запити на доступ угорі, щоб адміністратор їх не пропустив.
    .sort((a, b) => Number(b.role === 'pending') - Number(a.role === 'pending'))

  return (
    <>
      <PageHeading title="Працівники" description="Доступ до робочої системи">
        <Button variant="primary" onClick={() => dialog.open(<NewStaffForm />)}>＋ Додати працівника</Button>
      </PageHeading>
      <Panel>
        <div className="p-5 max-md:p-4">
          <input
            type="search"
            aria-label="Пошук працівника"
            placeholder="Пошук за ПІБ, логіном або роллю"
            value={query}
            onChange={event => setQuery(event.target.value)}
            className={`${fieldClass} md:max-w-96`}
          />
        </div>
        {!people.length && <Empty>Нікого не знайдено.</Empty>}
        {people.map(person => <Row key={person.id} person={person} />)}
      </Panel>
    </>
  )
}

function Row({ person }: { person: StaffPerson }) {
  const { user } = useOffice()
  const dialog = useDialog()
  const pending = person.role === 'pending'

  return (
    <article className="grid items-center gap-3 border-t border-line px-5 py-4 max-md:px-4 md:grid-cols-[1.3fr_1fr_290px]">
      <div className="min-w-0">
        <b className="break-words">{person.name}</b>
        <p className="text-[13px] text-muted">
          {person.telegram ? `Telegram ID ${person.id}` : 'Без Telegram'} · {person.login ? `Логін: ${person.login}` : 'Логіна ще немає'}
          {person.two_factor && ' · Код увімкнено'}
        </p>
      </div>
      <p className="flex flex-wrap items-center gap-1.5 text-sm">
        {person.admin && <b>Адміністратор ·</b>}
        {pending || person.role === 'blocked'
          ? <Badge tone={pending ? 'amber' : 'red'}>{staffRoleLabel(person.role)}</Badge>
          : staffRoleLabel(person.role)}
        {person.role === 'foreman' && ` · ${person.engineer}`}
        {person.requested && ` · Запит: ${staffRoleLabel(person.requested)}`}
      </p>
      {person.locked ? <span className="text-[13px] text-muted">Захищено</span> : (
        <div className="flex flex-wrap gap-2 md:justify-end">
          <Button size="sm" variant={pending ? 'primary' : 'default'} onClick={() => dialog.open(<AccessForm person={person} />)}>
            {pending ? 'Розглянути' : 'Змінити доступ'}
          </Button>
          {person.id !== user.tg_id && (
            <Button size="sm" onClick={() => dialog.open(<StaffLoginForm person={person} />)}>Логін і пароль</Button>
          )}
        </div>
      )}
    </article>
  )
}

export default StaffPage
