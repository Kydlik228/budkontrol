import { useEffect, useState } from 'react'
import { apiFile } from '../api'
import { buttonClass } from '../components/buttonClass'
import { downloadBlob } from '../lib/download'
import { notify } from '../lib/notify'
import type { Attachment } from '../types'
import PhotoViewer from './PhotoViewer'

interface Props {
  requestId: number
  file: Attachment
}

const PREVIEW_TYPES = ['image/jpeg', 'image/png', 'image/webp', 'image/avif', 'image/heic']

const hasPreview = (file: Attachment) => PREVIEW_TYPES.includes(file.imageType ?? '')

// Документ: фото відкриває на екрані, решту завантажує.
function FileLink({ requestId, file }: Props) {
  const [photo, setPhoto] = useState('')

  const open = async () => {
    try {
      const blob = await apiFile(requestId, file.key, hasPreview(file))
      if (blob.type.startsWith('image/')) setPhoto(URL.createObjectURL(blob))
      else downloadBlob(blob, file.name)
    } catch {
      notify('Файл недоступний')
    }
  }
  const close = () => {
    URL.revokeObjectURL(photo)
    setPhoto('')
  }

  return (
    <>
      <button type="button" onClick={open} className={`${buttonClass('default', 'sm')} break-all`}>{file.name}</button>
      {photo && <PhotoViewer src={photo} onClose={close} />}
    </>
  )
}

// Мініатюра фото, яка відкривається на весь екран.
export function PhotoThumb({ requestId, file, label }: Props & { label: string }) {
  const [src, setSrc] = useState('')
  const [failed, setFailed] = useState(false)
  const [opened, setOpened] = useState(false)

  useEffect(() => {
    let url = ''
    let active = true
    apiFile(requestId, file.key, true)
      .then(blob => {
        if (!active) return
        url = URL.createObjectURL(blob)
        setSrc(url)
      })
      .catch(() => active && setFailed(true))
    return () => {
      active = false
      URL.revokeObjectURL(url)
    }
  }, [requestId, file.key])

  return (
    <>
      <button
        type="button"
        disabled={!src}
        onClick={() => setOpened(true)}
        className="flex w-full flex-col items-center text-[13px] font-semibold text-[#245a98]"
      >
        {src
          ? <img src={src} alt={label} className="h-32 w-full bg-[#e4e9ef] object-contain max-md:h-28" />
          : <span className="grid h-32 w-full place-items-center bg-[#e4e9ef] text-muted">{failed ? 'Фото недоступне' : 'Завантаження…'}</span>}
        <span className="px-1 py-2">{label}</span>
      </button>
      {opened && <PhotoViewer src={src} onClose={() => setOpened(false)} />}
    </>
  )
}

export default FileLink
