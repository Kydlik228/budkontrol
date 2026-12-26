import type { DirectoryItem, Request } from '../types'

export const ENGINEERS = ['Саша', 'Олег']
export const BOTH_TEAMS = 'Обидва'
export const NO_TEAM = 'Не призначено'
export const TEAMS = [...ENGINEERS, NO_TEAM]

export function teamLabel(engineer?: string) {
  if (engineer === 'Олег') return 'Олег Шалун'
  if (engineer === BOTH_TEAMS) return 'Обидві команди'
  return engineer || NO_TEAM
}

export function findTeam(r: Omit<Request, 'team'>, directory: DirectoryItem[]) {
  if (r.engineer && ENGINEERS.includes(r.engineer)) return r.engineer
  return directory.find(item => item.name === r.person)?.engineer || NO_TEAM
}

// Кольори команд: свій колір у кожного головного інженера.
export function teamColors(engineer: string) {
  if (engineer === 'Саша') return { heading: 'bg-[#dbeafd] text-[#1b508e]', border: 'border-[#9dbfe9]' }
  if (engineer === 'Олег') return { heading: 'bg-[#fce8d3] text-[#824615]', border: 'border-[#dfb082]' }
  return { heading: 'bg-[#e8eaf1] text-[#475569]', border: 'border-[#b2bdcc]' }
}
