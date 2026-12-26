import { createContext, useContext } from 'react'
import type { ReactNode } from 'react'

interface DialogContextType {
  open: (content: ReactNode) => void // відкриває вікно поверх поточного
  closeAll: () => void
}

export const DialogContext = createContext<DialogContextType | null>(null)

// Закриває саме те вікно, всередині якого викликано.
export const CloseDialogContext = createContext<() => void>(() => {})

export function useDialog() {
  const context = useContext(DialogContext)
  const close = useContext(CloseDialogContext)
  if (!context) throw new Error('useDialog має використовуватись всередині DialogProvider')
  return { ...context, close }
}
