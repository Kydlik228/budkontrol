import AccountantActions from '../accounting/AccountantActions'
import ForemanActions from '../foreman/ForemanActions'
import PtoActions from '../pto/PtoActions'
import type { Request } from '../types'

// Дії в картці заявки. Кожна роль бачить лише свої.
function RequestActions({ request }: { request: Request }) {
  return (
    <div className="sticky top-0 z-2 flex flex-wrap gap-2 bg-white py-2 *:flex-1 empty:hidden max-md:*:min-w-32">
      <ForemanActions request={request} />
      <PtoActions request={request} />
      <AccountantActions request={request} />
    </div>
  )
}

export default RequestActions
