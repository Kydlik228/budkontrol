export type ButtonVariant = 'default' | 'primary' | 'danger' | 'link'
export type ButtonSize = 'sm' | 'md' | 'lg'

const VARIANTS: Record<ButtonVariant, string> = {
  default: 'border border-[#cdd7df] bg-white text-[#26384a] hover:bg-[#edf4f6]',
  primary: 'border border-brand bg-brand text-white hover:bg-brand-dark',
  danger: 'border border-[#e8aeba] bg-[#fff0f2] text-[#9c253a] hover:bg-[#ffe0e5]',
  link: 'text-brand hover:underline',
}

const SIZES: Record<ButtonSize, string> = {
  sm: 'min-h-9 rounded-lg px-2.5 py-1.5 text-[13px] max-md:min-h-11',
  md: 'min-h-11 rounded-lg px-4 py-2 text-sm',
  lg: 'min-h-12 rounded-[10px] px-4 py-3',
}

// Вигляд кнопки. Потрібен окремо для посилань, які виглядають як кнопки.
export const buttonClass = (variant: ButtonVariant = 'default', size: ButtonSize = 'md') =>
  `inline-flex items-center justify-center gap-2 font-semibold disabled:cursor-not-allowed disabled:opacity-50 ${VARIANTS[variant]} ${SIZES[size]}`
