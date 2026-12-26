import PageHeading from '../components/PageHeading'
import { statusOf } from '../lib/finance'
import { useOffice } from '../office/OfficeContext'
import Registry from '../requests/Registry'

function ClosedPage() {
  const { active } = useOffice()
  return (
    <>
      <PageHeading title="Закриті заявки" description="Повністю оплачені та закриті заявки" />
      <Registry title="Закриті заявки" requests={active.filter(r => statusOf(r) === 'closed')} />
    </>
  )
}

export default ClosedPage
