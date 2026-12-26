import type { ButtonHTMLAttributes } from 'react'
import { buttonClass } from './buttonClass'
import type { ButtonSize, ButtonVariant } from './buttonClass'

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant
  size?: ButtonSize
}

function Button({ variant, size, type = 'button', className = '', ...props }: ButtonProps) {
  return <button type={type} className={`${buttonClass(variant, size)} ${className}`} {...props} />
}

export default Button
