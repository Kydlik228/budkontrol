import { useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import Button from '../components/Button'
import CameraDialog from './CameraDialog'
import { copyPhoto } from './photos'

interface Props {
  multiple?: boolean
  limit?: number // скільки ще фото можна додати
  onAdd: (photos: File[]) => void
  onReading: (reading: boolean) => void // доки фото обробляється, форму не можна надіслати
}

function PhotoInput({ multiple, limit = Infinity, onAdd, onReading }: Props) {
  const cameraRef = useRef<HTMLInputElement>(null)
  const galleryRef = useRef<HTMLInputElement>(null)
  const [camera, setCamera] = useState(false)
  const [status, setStatus] = useState('')
  const [reading, setReading] = useState(false)

  const add = async (files: File[]) => {
    if (!files.length || reading) return
    if (files.length > limit) {
      setStatus('Дозволено до 5 фото.')
      return
    }
    setReading(true)
    onReading(true)
    setStatus('Обробка фото…')
    try {
      const copies: File[] = []
      for (const file of files) copies.push(await copyPhoto(file))
      onAdd(copies)
      setStatus('')
    } catch (error) {
      setStatus(error instanceof Error ? error.message : 'Не вдалося обробити фото.')
    } finally {
      setReading(false)
      onReading(false)
    }
  }

  const choose = (event: ChangeEvent<HTMLInputElement>) => {
    const files = [...(event.target.files ?? [])]
    // Очищаємо поле, щоб те саме фото можна було вибрати ще раз.
    event.target.value = ''
    add(files)
  }
  const takePhoto = () => (/Android/i.test(navigator.userAgent) ? setCamera(true) : cameraRef.current?.click())

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex flex-wrap gap-2 max-md:*:flex-1">
        <Button disabled={reading} onClick={takePhoto}>Зробити фото</Button>
        <Button disabled={reading} onClick={() => galleryRef.current?.click()}>Вибрати з галереї</Button>
      </div>
      <input ref={cameraRef} hidden type="file" accept="image/*" capture="environment" onChange={choose} />
      <input ref={galleryRef} hidden type="file" accept="image/*" multiple={multiple} onChange={choose} />
      {status && <p role="status" className="text-sm text-danger">{status}</p>}
      {camera && <CameraDialog onPhoto={photo => add([photo])} onError={setStatus} onClose={() => setCamera(false)} />}
    </div>
  )
}

export default PhotoInput
