import Notice from '../components/Notice'
import PageHeading from '../components/PageHeading'
import Panel from '../components/Panel'

function HelpPage() {
  return (
    <>
      <PageHeading title="Довідка" description="Правила користування системою" />
      <Panel className="flex flex-col gap-4 p-5">
        <h2 className="text-lg font-bold">Порядок роботи</h2>
        <ol className="list-decimal space-y-2 pl-6 leading-relaxed">
          <li>Виконроб подає заявку на роботи або на відшкодування чеків: сума та фото кожного чека.</li>
          <li>ВТВ погоджує суму або повертає заявку на доопрацювання.</li>
          <li>Бухгалтерія записує фактичні оплати. Виконроб може подати звіт за погодженою заявкою ще до оплати.</li>
          <li>ВТВ погоджує звіт. Бухгалтерія проводить погоджені чеки та звіти в обліковій програмі й підтверджує це в окремій вкладці.</li>
        </ol>
        <Notice>
          Логін, роль і команду працівника призначає адміністратор. Система не здійснює банківських платежів, а лише
          обліковує їх.
        </Notice>
      </Panel>
    </>
  )
}

export default HelpPage
