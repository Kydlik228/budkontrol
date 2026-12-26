import type { ReactNode } from 'react'
import Empty from '../components/Empty'
import { ownTeam } from '../lib/permissions'
import { ENGINEERS, TEAMS, teamColors } from '../lib/teams'
import { useOffice } from '../office/OfficeContext'
import type { Request } from '../types'

interface Props {
  requests: Request[]
  team: string // вибраний фільтр
  summary: (requests: Request[]) => ReactNode
  children: (requests: Request[]) => ReactNode
}

// Ділить список за головними інженерами.
function TeamSections({ requests, team: selected, summary, children }: Props) {
  const { role } = useOffice()
  const own = ownTeam(role)
  const groups = TEAMS
    .map(team => ({ team, items: requests.filter(r => r.team === team) }))
    .filter(({ team, items }) =>
      items.length || (ENGINEERS.includes(team) && (!selected || selected === team) && (!own || own === team)))

  if (!groups.length) return <Empty>Немає заявок.</Empty>
  return groups.map(({ team, items }) => {
    const colors = teamColors(team)
    return (
      <section key={team} className={`mx-3 mb-5 overflow-hidden rounded-xl border max-md:mx-2 ${colors.border}`}>
        <div className={`flex flex-wrap items-center justify-between gap-3 border-b border-l-[5px] px-4 py-4 max-md:p-3 ${colors.heading} ${colors.border}`}>
          <h3 className="text-[17px] font-bold">Головний інженер: {team}</h3>
          <span className="text-[13px] font-semibold">{summary(items)}</span>
        </div>
        {children(items)}
      </section>
    )
  })
}

export default TeamSections
