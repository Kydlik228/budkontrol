import { useId } from 'react'
import type { InputHTMLAttributes, ReactNode } from 'react'

interface Props extends Omit<InputHTMLAttributes<HTMLInputElement>, 'onChange'> {
  label: string
  value: string
  onChange: (value: string) => void
  action?: ReactNode // кнопка всередині поля праворуч
}

function TextField({ label, onChange, action, ...props }: Props) {
  const id = useId()

  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block font-semibold">{label}</label>
      <div className="relative">
        <input
          id={id}
          onChange={event => onChange(event.target.value)}
          className={`w-full rounded-[10px] border border-line bg-white p-3 ${action ? 'pr-24' : ''}`}
          {...props}
        />
        {action && <div className="absolute inset-y-0 right-1 flex items-center">{action}</div>}
      </div>
    </div>
  )
}

export default TextField
