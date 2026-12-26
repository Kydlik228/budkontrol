import PageHeading from '../components/PageHeading'
import { statusOf } from '../lib/finance'
import { useOffice } from '../office/OfficeContext'
import Registry from '../requests/Registry'

function RequestsPage() {
  const { active } = useOffice()
  return (
    <>
      <PageHeading title="Реєстр заявок" description="Фінансові операції за об’єктами" />
      <Registry title="Заявки" requests={active.filter(r => statusOf(r) !== 'closed')} />
    </>
  )
}

export default RequestsPage
