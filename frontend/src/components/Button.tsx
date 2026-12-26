import type { ButtonHTMLAttributes } from 'react'

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'link'
}

const VARIANTS = {
  primary: 'bg-brand px-4 py-3 font-semibold text-white hover:bg-brand-dark',
  link: 'px-2 py-2 text-brand hover:underline',
}

function Button({ variant = 'primary', type = 'button', className = '', ...props }: Props) {
  return <button type={type} className={`rounded-[10px] disabled:opacity-50 ${VARIANTS[variant]} ${className}`} {...props} />
}

export default Button
