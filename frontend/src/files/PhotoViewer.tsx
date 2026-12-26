import { useEffect, useRef } from 'react'
import { createPortal } from 'react-dom'
import { enablePhotoZoom } from './photoZoom'

// Фото на весь екран поверх усіх вікон.
function PhotoViewer({ src, onClose }: { src: string; onClose: () => void }) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const paneRef = useRef<HTMLDivElement>(null)
  const stopZoom = useRef(() => {})

  useEffect(() => {
    const dialog = dialogRef.current
    if (dialog && !dialog.open) dialog.showModal()
    return () => stopZoom.current()
  }, [])

  return createPortal(
    <dialog
      ref={dialogRef}
      aria-label="Перегляд фото"
      onClose={onClose}
      className="fixed inset-0 m-0 h-dvh max-h-none w-screen max-w-none overflow-hidden bg-[#0b0e12] text-white"
    >
      <div ref={paneRef} className="absolute inset-0 touch-none overflow-hidden select-none">
        <img
          src={src}
          alt="Фото"
          draggable={false}
          className="size-full origin-center object-contain"
          onLoad={event => {
            stopZoom.current()
            if (paneRef.current) stopZoom.current = enablePhotoZoom(paneRef.current, event.currentTarget)
          }}
        />
      </div>
      <button
        type="button"
        autoFocus
        onClick={onClose}
        className="absolute top-[calc(12px+max(env(safe-area-inset-top,0px),var(--tg-content-safe-area-inset-top,0px)))] right-[calc(12px+env(safe-area-inset-right,0px))] min-h-11 rounded-full border border-white/45 bg-[#131920eb] px-4 font-semibold"
      >
        × Закрити
      </button>
    </dialog>,
    document.body,
  )
}

export default PhotoViewer
