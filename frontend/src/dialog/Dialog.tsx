import type { ReactNode } from 'react'
import TestTag from '../components/TestTag'
import { useDialog } from './DialogContext'

interface Props {
  title: string
  wide?: boolean
  children: ReactNode
}

// Заголовок і вміст вікна. Саме вікно створює DialogProvider.
function Dialog({ title, wide, children }: Props) {
  const { close } = useDialog()

  return (
    <div className={`flex flex-col gap-4 p-6 max-md:w-full max-md:p-4 ${wide ? 'w-[min(1060px,calc(100vw-24px))]' : 'w-[min(620px,calc(100vw-24px))]'}`}>
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-[23px] leading-tight font-bold max-md:text-xl"><TestTag /> {title}</h2>
        <button
          type="button"
          aria-label="Закрити"
          onClick={close}
          className="size-9 shrink-0 rounded-full bg-[#eef2f5] text-xl leading-none text-[#53657a]"
        >
          ×
        </button>
      </div>
      {children}
    </div>
  )
}

export default Dialog
