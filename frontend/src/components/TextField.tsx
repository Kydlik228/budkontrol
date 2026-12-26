import { useId } from 'react'
import type { InputHTMLAttributes, ReactNode, TextareaHTMLAttributes } from 'react'
import { fieldClass } from './fieldClass'

interface Common {
  label: string
  value: string
  onChange: (value: string) => void
}

type TextProps = Common & Omit<InputHTMLAttributes<HTMLInputElement>, keyof Common> & {
  action?: ReactNode // кнопка всередині поля праворуч
}

const labelClass = 'mb-1.5 block text-sm font-semibold'

function TextField({ label, onChange, action, ...props }: TextProps) {
  const id = useId()

  return (
    <div className="min-w-0">
      <label htmlFor={id} className={labelClass}>{label}</label>
      <div className="relative">
        <input id={id} onChange={event => onChange(event.target.value)} className={`${fieldClass} ${action ? 'pr-24' : ''}`} {...props} />
        {action && <div className="absolute inset-y-0 right-1 flex items-center">{action}</div>}
      </div>
    </div>
  )
}

type AreaProps = Common & Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, keyof Common>

export function TextArea({ label, onChange, ...props }: AreaProps) {
  const id = useId()

  return (
    <div>
      <label htmlFor={id} className={labelClass}>{label}</label>
      <textarea id={id} rows={3} onChange={event => onChange(event.target.value)} className={fieldClass} {...props} />
    </div>
  )
}

type SelectProps = Common & {
  options: (string | { value: string; label: string })[]
  placeholder?: string // порожній варіант, який не можна надіслати
}

export function SelectField({ label, value, onChange, options, placeholder }: SelectProps) {
  const id = useId()

  return (
    <div className="min-w-0">
      <label htmlFor={id} className={labelClass}>{label}</label>
      <select id={id} required={!!placeholder} value={value} onChange={event => onChange(event.target.value)} className={fieldClass}>
        {placeholder && <option value="" disabled>{placeholder}</option>}
        {options.map(option => {
          const item = typeof option === 'string' ? { value: option, label: option } : option
          return <option key={item.value} value={item.value}>{item.label}</option>
        })}
      </select>
    </div>
  )
}

export function AmountField({ max, ...props }: Common & { max?: number; disabled?: boolean; required?: boolean }) {
  return <TextField type="number" inputMode="decimal" step="0.01" min="0.01" max={max} placeholder="0,00" required {...props} />
}

export default TextField
