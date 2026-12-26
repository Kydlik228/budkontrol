import type { ReactNode } from 'react'
import Button from '../components/Button'
import { useSubmit } from '../hooks/useSubmit'
import { useDialog } from './DialogContext'

interface Props {
  submit: string
  danger?: boolean
  onSubmit: () => Promise<void>
  details?: ReactNode // довідкова частина під кнопками
  children: ReactNode
}

// Форма всередині вікна: поля, помилка й кнопки, які завжди видно під час прокручування.
function ActionForm({ submit, danger, onSubmit, details, children }: Props) {
  const { close } = useDialog()
  const form = useSubmit(onSubmit)

  return (
    <form onSubmit={form.onSubmit} className="flex flex-col gap-4">
      {children}
      <div className={`sticky z-2 flex flex-col gap-2 border-line bg-white ${details ? 'top-0 border-y py-2.5' : 'bottom-0 border-t py-3'}`}>
        {form.error && <p role="alert" className="text-sm text-danger">{form.error}</p>}
        <div className="flex justify-end gap-2 max-md:*:flex-1">
          <Button onClick={close}>Скасувати</Button>
          <Button type="submit" variant={danger ? 'danger' : 'primary'} disabled={form.loading}>
            {form.loading ? 'Зачекайте…' : submit}
          </Button>
        </div>
      </div>
      {details}
    </form>
  )
}

export default ActionForm
