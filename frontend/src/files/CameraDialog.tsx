import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import Button from '../components/Button'
import { imageFromFrame } from './photos'

interface Props {
  onPhoto: (photo: File) => void
  onError: (message: string) => void
  onClose: () => void
}

const NO_CAMERA = 'Камера недоступна. Дозвольте доступ до камери або зробіть знімок на телефоні й виберіть його з галереї.'
const VIDEO = { facingMode: { ideal: 'environment' }, width: { ideal: 2400 }, height: { ideal: 1800 } }

// Власна камера для Android: там Telegram не відкриває системну.
function CameraDialog({ onPhoto, onError, onClose }: Props) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const videoRef = useRef<HTMLVideoElement>(null)
  const [ready, setReady] = useState(false)

  useEffect(() => {
    let stream: MediaStream | undefined
    let active = true
    const dialog = dialogRef.current
    if (dialog && !dialog.open) dialog.showModal()

    const start = async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: VIDEO, audio: false })
        if (!active || !videoRef.current) return stop()
        videoRef.current.srcObject = stream
        await videoRef.current.play()
        setReady(true)
      } catch {
        if (!active) return
        onError(NO_CAMERA)
        onClose()
      }
    }
    const stop = () => stream?.getTracks().forEach(track => track.stop())

    start()
    window.addEventListener('pagehide', stop)
    return () => {
      active = false
      stop()
      window.removeEventListener('pagehide', stop)
    }
    // Камеру вмикаємо один раз, коли вікно відкрилося.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const snap = async () => {
    const video = videoRef.current
    if (!video) return
    setReady(false)
    try {
      onPhoto(await imageFromFrame(video, video.videoWidth, video.videoHeight))
    } catch (error) {
      onError(error instanceof Error ? error.message : NO_CAMERA)
    }
    onClose()
  }

  return createPortal(
    <dialog ref={dialogRef} aria-label="Камера" onClose={onClose} className="m-auto max-w-[96vw] rounded-2xl p-3 backdrop:bg-[#13253888]">
      <video ref={videoRef} autoPlay muted playsInline className="max-h-[68vh] w-full" />
      <div className="mt-3 flex gap-2 *:flex-1">
        <Button variant="primary" disabled={!ready} onClick={snap}>Зняти</Button>
        <Button onClick={onClose}>Скасувати</Button>
      </div>
    </dialog>,
    document.body,
  )
}

export default CameraDialog
