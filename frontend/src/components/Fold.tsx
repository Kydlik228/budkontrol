import type { ReactNode } from 'react'

interface Props {
  title: string
  count?: string | number
  open?: boolean
  children: ReactNode
}

function Fold({ title, count, open, children }: Props) {
  return (
    <details open={open} className="group rounded-lg border border-line px-3">
      <summary className="flex cursor-pointer list-none items-center gap-3 py-3.5 text-sm font-bold text-[#2c4c67] [&::-webkit-details-marker]:hidden">
        <span aria-hidden="true" className="text-lg leading-none text-brand group-open:hidden">+</span>
        <span aria-hidden="true" className="hidden text-lg leading-none text-brand group-open:inline">−</span>
        {title}
        {count !== undefined && <span className="ml-auto rounded bg-[#eef3f6] px-2 py-1 text-xs font-medium text-muted">{count}</span>}
      </summary>
      <div className="flex flex-col gap-2 pb-3 text-sm">{children}</div>
    </details>
  )
}

export default Fold
