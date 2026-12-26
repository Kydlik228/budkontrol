import { useState } from 'react'
import Button from '../components/Button'
import Empty from '../components/Empty'
import PageHeading from '../components/PageHeading'
import Panel from '../components/Panel'
import { countRequests } from '../lib/plural'
import { readSetting, saveSetting } from '../lib/storage'
import FilterBar from '../requests/FilterBar'
import RequestTable from '../requests/RequestTable'
import { useFilters } from '../requests/useFilters'
import type { Request } from '../types'
import ForemanCards from './ForemanCards'
import { useRequestForms } from './useRequestForms'

const LAYOUT_KEY = 'budkontrolRequestLayout'
const LAYOUTS = [{ value: 'cards', label: 'Картки' }, { value: 'list', label: 'Список' }]

interface Props {
  title: string
  description: string
  requests: Request[]
  canCreate?: boolean
}

// Заявки виконроба картками або списком. Вибраний вигляд браузер пам'ятає.
function ForemanRequests({ title, description, requests, canCreate }: Props) {
  const filters = useFilters()
  const forms = useRequestForms()
  const [layout, setLayout] = useState(() => (readSetting(LAYOUT_KEY) === 'list' ? 'list' : 'cards'))
  const visible = filters.apply(requests)

  const changeLayout = (value: string) => {
    saveSetting(LAYOUT_KEY, value)
    setLayout(value)
  }

  return (
    <>
      <PageHeading title={title} description={description}>
        {canCreate && <Button variant="primary" onClick={forms.createWork}>＋ Заявка на роботи</Button>}
      </PageHeading>
      <Panel>
        <div className="flex flex-wrap items-center justify-between gap-3 p-5 max-md:p-4">
          <p className="text-sm text-muted">{countRequests(visible.length)}</p>
          <div className="flex gap-2">
            {LAYOUTS.map(({ value, label }) => (
              <Button key={value} size="sm" variant={layout === value ? 'primary' : 'default'} aria-pressed={layout === value} onClick={() => changeLayout(value)}>
                {label}
              </Button>
            ))}
          </div>
        </div>
        <FilterBar filters={filters} />
        {!visible.length && <Empty>Немає заявок за вибраними умовами.</Empty>}
        {visible.length > 0 && (layout === 'list'
          ? <RequestTable requests={visible} tableOnly />
          : <div className="px-5 pb-5 max-md:px-3"><ForemanCards requests={visible} /></div>)}
      </Panel>
    </>
  )
}

export default ForemanRequests
