import type { ReactNode } from 'react'

function Panel({ className = '', children }: { className?: string; children: ReactNode }) {
  return (
    <section className={`min-w-0 rounded-xl border border-line bg-white shadow-[0_2px_5px_#13263c0d] ${className}`}>
      {children}
    </section>
  )
}

export default Panel
