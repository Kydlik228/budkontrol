import type { ReactNode } from 'react'

const TONES = {
  info: 'bg-brand-soft text-[#245e53]',
  warning: 'bg-[#fff0d6] text-[#8f5a12]',
  danger: 'bg-[#ffebed] text-[#902c37]',
}

function Notice({ tone = 'info', children }: { tone?: keyof typeof TONES; children: ReactNode }) {
  return <div className={`rounded-lg p-3 text-sm leading-relaxed ${TONES[tone]}`}>{children}</div>
}

export default Notice
