import PageHeading from '../components/PageHeading'
import ForemanRequests from '../foreman/ForemanRequests'
import { statusOf } from '../lib/finance'
import { isForeman } from '../lib/permissions'
import { useOffice } from '../office/OfficeContext'
import Registry from '../requests/Registry'

function RequestsPage() {
  const { active, role, user } = useOffice()
  const requests = active.filter(r => statusOf(r) !== 'closed')

  if (isForeman(role)) {
    return <ForemanRequests canCreate title={user.tester ? 'Спільні тестові заявки' : 'Мої заявки'} description="Фінансові операції за об’єктами" requests={requests} />
  }
  return (
    <>
      <PageHeading title="Реєстр заявок" description="Фінансові операції за об’єктами" />
      <Registry title="Заявки" requests={requests} />
    </>
  )
}

export default RequestsPage
