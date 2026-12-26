import { useState } from 'react'
import Button from '../components/Button'
import Notice from '../components/Notice'
import PageHeading from '../components/PageHeading'
import Panel from '../components/Panel'
import TextField, { SelectField } from '../components/TextField'
import { useSubmit } from '../hooks/useSubmit'
import { paid, sum } from '../lib/finance'
import { money } from '../lib/format'
import { ownTeam } from '../lib/permissions'
import { count } from '../lib/plural'
import { BOTH_TEAMS, ENGINEERS, teamColors, teamLabel } from '../lib/teams'
import { useOffice } from '../office/OfficeContext'
import EditingNotice from '../requests/EditingNotice'
import { useOperation } from '../requests/useOperation'
import type { Project } from '../types'

const TEAM_OPTIONS = [...ENGINEERS, BOTH_TEAMS].map(value => ({ value, label: teamLabel(value) }))

function ProjectsPage() {
  const { projects, role } = useOffice()
  const own = ownTeam(role)
  const groups = own ? [own, BOTH_TEAMS] : [...ENGINEERS, BOTH_TEAMS, '']

  return (
    <>
      <PageHeading title="Об’єкти будівництва" description="Об’єкти доступні виконробам лише їхньої команди." />
      <div className="flex flex-col gap-5">
        <AddProject own={own} />
        {groups.map(team => {
          const items = projects.filter(project => (project.engineer ?? '') === team)
          return (
            <Panel key={team} className="overflow-hidden">
              <div className={`flex items-center justify-between gap-3 px-5 py-4 max-md:px-4 ${teamColors(team).heading}`}>
                <h2 className="text-lg font-bold">{team ? teamLabel(team) : 'Без інженера'}</h2>
                <span className="text-sm">{count(items.length, 'об’єкт', 'об’єкти', 'об’єктів')}</span>
              </div>
              {!team && items.length > 0 && (
                <div className="p-4 pb-0">
                  <Notice tone="warning">Призначте інженера наявним об’єктам, щоб виконроби могли подавати нові заявки.</Notice>
                </div>
              )}
              {items.length
                ? <div className="grid gap-3 p-4 md:grid-cols-2 xl:grid-cols-3">{items.map(project => <Card key={project.name} project={project} canAssign={!own} />)}</div>
                : <p className="p-5 text-sm text-muted">Немає об’єктів.</p>}
            </Panel>
          )
        })}
      </div>
    </>
  )
}

// Головний інженер додає об'єкти лише своїй команді.
function AddProject({ own }: { own: string | null }) {
  const operate = useOperation()
  const [name, setName] = useState('')
  const [engineer, setEngineer] = useState(own ?? '')
  const { error, loading, onSubmit } = useSubmit(async () => {
    await operate({ name, engineer }, { message: 'Об’єкт додано.' }, '/project')
    setName('')
    setEngineer(own ?? '')
  })

  return (
    <Panel className="p-5 max-md:p-4">
      <h2 className="mb-4 text-lg font-bold">Додати об’єкт</h2>
      <form onSubmit={onSubmit} className="grid items-end gap-4 md:grid-cols-[2fr_1fr_auto]">
        <TextField label="Назва об’єкта" value={name} onChange={setName} required maxLength={160} placeholder="Наприклад, реконструкція ліцею" />
        {own
          ? <TextField label="Головний інженер" value={teamLabel(own)} onChange={() => {}} disabled />
          : <SelectField label="Головний інженер" value={engineer} onChange={setEngineer} options={TEAM_OPTIONS} placeholder="Оберіть інженера" />}
        <Button type="submit" variant="primary" disabled={loading}>Додати об’єкт</Button>
      </form>
      {error && <p role="alert" className="mt-3 text-sm text-danger">{error}</p>}
    </Panel>
  )
}

function Card({ project, canAssign }: { project: Project; canAssign: boolean }) {
  const { active } = useOffice()
  const requests = active.filter(r => r.project === project.name)

  return (
    <article className="flex flex-col gap-2 rounded-xl border border-line p-4">
      <h3 className="font-bold break-words">{project.name}</h3>
      <p className="flex flex-wrap gap-x-4 text-sm text-muted">
        <span>Заявок: <b className="text-ink">{requests.length}</b></span>
        <span>Видано: <b className="text-ink">{money(sum(requests.map(paid)))}</b></span>
      </p>
      {canAssign && <AssignTeam key={project.engineer} project={project} />}
    </article>
  )
}

function AssignTeam({ project }: { project: Project }) {
  const operate = useOperation()
  const [engineer, setEngineer] = useState(project.engineer ?? '')
  const changed = engineer !== (project.engineer ?? '')
  const { error, loading, onSubmit } = useSubmit(() => operate(
    { action: 'assign', name: project.name, previous: project.engineer, engineer },
    { message: 'Команду об’єкта збережено.' },
    '/project',
  ))

  return (
    <form onSubmit={onSubmit} className="mt-auto flex flex-col gap-2">
      <SelectField label="Команда" value={engineer} onChange={setEngineer} options={TEAM_OPTIONS} placeholder="Оберіть інженера" />
      {changed && (
        <>
          <EditingNotice kind="project" id={project.name} />
          <Button type="submit" size="sm" variant="primary" disabled={loading}>Зберегти команду</Button>
        </>
      )}
      {error && <p role="alert" className="text-sm text-danger">{error}</p>}
    </form>
  )
}

export default ProjectsPage
