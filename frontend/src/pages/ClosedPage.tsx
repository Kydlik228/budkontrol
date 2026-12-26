import PageHeading from '../components/PageHeading'
import ForemanRequests from '../foreman/ForemanRequests'
import { statusOf } from '../lib/finance'
import { isForeman } from '../lib/permissions'
import { useOffice } from '../office/OfficeContext'
import Registry from '../requests/Registry'

function ClosedPage() {
  const { active, role } = useOffice()
  const requests = active.filter(r => statusOf(r) === 'closed')

  if (isForeman(role)) {
    return <ForemanRequests title="Закриті заявки" description="Повністю оплачені та закриті заявки" requests={requests} />
  }
  return (
    <>
      <PageHeading title="Закриті заявки" description="Повністю оплачені та закриті заявки" />
      <Registry title="Закриті заявки" requests={requests} />
    </>
  )
}

export default ClosedPage
