import type { ReactNode } from 'react'

const TONES = {
  blue: 'border-[#c5dafa] bg-[#dceaff] text-[#174e94]',
  teal: 'border-[#afd8d0] bg-[#dfeeed] text-[#0b6257]',
  green: 'border-[#b4e1c9] bg-[#d8f4e3] text-[#0c6a43]',
  amber: 'border-[#ecd0a0] bg-[#ffefcf] text-[#7d4d08]',
  violet: 'border-[#dac3ef] bg-[#f0e4fc] text-[#69409d]',
  red: 'border-[#f2bac7] bg-[#ffe0e4] text-[#9c253a]',
}

export type Tone = keyof typeof TONES

function Badge({ tone, children }: { tone: Tone; children: ReactNode }) {
  return <span className={`inline-block rounded-md border px-2 py-1 text-xs leading-tight font-semibold ${TONES[tone]}`}>{children}</span>
}

export default Badge
