import { useState } from 'react'
import PhotoViewer from './PhotoViewer'
import { useObjectUrl } from './useObjectUrl'

// Щойно додане фото, ще не надіслане на сервер.
function LocalPhoto({ file }: { file: File }) {
  const url = useObjectUrl(file)
  const [opened, setOpened] = useState(false)

  return (
    <>
      <button type="button" aria-label={`Переглянути ${file.name}`} onClick={() => setOpened(true)} className="block w-full">
        {url && <img src={url} alt={file.name} className="h-32 w-full rounded bg-[#e4e9ef] object-contain" />}
      </button>
      {opened && <PhotoViewer src={url} onClose={() => setOpened(false)} />}
    </>
  )
}

export default LocalPhoto
