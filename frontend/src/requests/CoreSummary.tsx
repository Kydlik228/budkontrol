import type { Request } from '../types'
import { MEASURES, formatMeasure } from './measures'

function CoreSummary({ request, compact }: { request: Request; compact?: boolean }) {
  return (
    <dl className={`grid grid-cols-2 gap-2 ${compact ? '' : 'md:grid-cols-4'}`}>
      {MEASURES.map(measure => (
        <div key={measure.label} className={`flex min-w-0 flex-col justify-between gap-1.5 rounded-lg px-2.5 py-3 ${measure.color}`}>
          <dt className="text-[13px] leading-snug font-semibold">{measure.label}</dt>
          <dd className="text-[17px] leading-tight font-bold break-words">{formatMeasure(measure, request)}</dd>
        </div>
      ))}
    </dl>
  )
}

export default CoreSummary
