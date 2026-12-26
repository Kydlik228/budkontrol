import type { ReactNode } from 'react'

function PageHeading({ title, description, children }: { title: string; description: string; children?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 className="mb-1.5 text-3xl leading-tight font-bold tracking-tight text-nav max-md:text-2xl">{title}</h1>
        <p className="text-[15px] text-muted">{description}</p>
      </div>
      {children}
    </div>
  )
}

export default PageHeading
