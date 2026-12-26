import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { CloseDialogContext, DialogContext } from './DialogContext'

interface Item {
  id: number
  content: ReactNode
}

// Вікна складаються стосом: після форми знову видно картку заявки, з якої її відкрили.
export function DialogProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Item[]>([])
  const nextId = useRef(1)

  const open = (content: ReactNode) => setItems(current => [...current, { id: nextId.current++, content }])
  const close = (id: number) => setItems(current => current.filter(item => item.id !== id))
  const closeAll = () => setItems([])

  return (
    <DialogContext.Provider value={{ open, closeAll }}>
      {children}
      {items.map(item => (
        <DialogWindow key={item.id} onClose={() => close(item.id)}>{item.content}</DialogWindow>
      ))}
    </DialogContext.Provider>
  )
}

function DialogWindow({ onClose, children }: { onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
  }, [])

  return (
    <dialog
      ref={ref}
      // У React подія спливає й від перегляду фото чи камери, відкритих усередині вікна.
      onClose={event => event.target === ref.current && onClose()}
      onClick={event => event.target === ref.current && onClose()}
      className="m-auto max-h-[92dvh] w-fit max-w-[calc(100%-24px)] overflow-y-auto rounded-2xl bg-white text-ink shadow-[0_15px_80px_#10243750] backdrop:bg-[#13253888] max-md:mb-0 max-md:w-full max-md:max-w-full max-md:rounded-b-none"
    >
      <CloseDialogContext.Provider value={onClose}>{children}</CloseDialogContext.Provider>
    </dialog>
  )
}
