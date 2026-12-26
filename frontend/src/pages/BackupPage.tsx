import { downloadExcel, downloadJson } from '../backup/backup'
import Button from '../components/Button'
import Notice from '../components/Notice'
import PageHeading from '../components/PageHeading'
import Panel from '../components/Panel'
import { notify } from '../lib/notify'
import { countRequests } from '../lib/plural'
import { useOffice } from '../office/OfficeContext'

function BackupPage() {
  const office = useOffice()

  const saveExcel = () => {
    downloadExcel(office)
    notify('Excel підготовлено для завантаження.')
  }
  const saveJson = () => {
    downloadJson(office)
    notify('JSON підготовлено для завантаження.')
  }

  return (
    <>
      <PageHeading title="Резервні копії" description="Завантаження даних на ваш комп’ютер" />
      <div className="flex flex-col gap-5">
        <div className="grid gap-5 md:grid-cols-2">
          <Panel className="flex flex-col items-start gap-3 p-5">
            <h2 className="text-lg font-bold">Excel</h2>
            <p className="text-sm text-muted">Реєстри за інженерами, роботи, видачі, звіти, чеки, коригування та історія на окремих аркушах.</p>
            <Button variant="primary" className="mt-auto" onClick={saveExcel}>Завантажити Excel</Button>
          </Panel>
          <Panel className="flex flex-col items-start gap-3 p-5">
            <h2 className="text-lg font-bold">JSON</h2>
            <p className="text-sm text-muted">Усі дані заявок без змін, для технічного перенесення.</p>
            <Button variant="primary" className="mt-auto" onClick={saveJson}>Завантажити JSON</Button>
          </Panel>
        </div>
        <Notice>У файлах: {countRequests(office.requests.length)}. Фото й документи до них не входять. Повні копії бази регулярно робить сам сервер.</Notice>
      </div>
    </>
  )
}

export default BackupPage
