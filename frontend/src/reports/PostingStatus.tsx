import Badge from '../components/Badge'
import type { Report } from '../types'

function PostingStatus({ report }: { report: Report }) {
  if (report.state === 'pending') return <Badge tone="violet">На перевірці</Badge>
  if (report.state !== 'accepted') return null
  return report.posting
    ? <Badge tone="green">Проведено в обліковій програмі</Badge>
    : <Badge tone="amber">Очікує проведення</Badge>
}

export default PostingStatus
