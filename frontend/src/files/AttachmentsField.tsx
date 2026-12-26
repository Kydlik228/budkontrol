import { useRef } from 'react'
import Button from '../components/Button'
import LocalPhoto from './LocalPhoto'
import PhotoInput from './PhotoInput'
import type { Attachments } from './useAttachments'

const PHOTO_LIMIT = 5

function AttachmentsField({ attachments }: { attachments: Attachments }) {
  const { photos, setPhotos, documents, setDocuments, setReading } = attachments
  const inputRef = useRef<HTMLInputElement>(null)

  return (
    <div className="flex flex-col gap-3">
      <PhotoInput
        multiple
        limit={PHOTO_LIMIT - photos.length}
        onAdd={added => setPhotos(current => [...current, ...added])}
        onReading={setReading}
      />
      {photos.length > 0 && (
        <div className="grid grid-cols-[repeat(auto-fill,minmax(130px,1fr))] gap-2">
          {photos.map((photo, index) => (
            <div key={`${photo.name}-${index}`} className="flex flex-col gap-1.5">
              <LocalPhoto file={photo} />
              <Button size="sm" variant="danger" onClick={() => setPhotos(photos.filter(item => item !== photo))}>Видалити фото</Button>
            </div>
          ))}
        </div>
      )}
      <Button className="self-start" onClick={() => inputRef.current?.click()}>Додати документ (PDF, Excel, Word)</Button>
      <input
        ref={inputRef}
        hidden
        multiple
        type="file"
        accept=".pdf,.xlsx,.docx"
        onChange={event => {
          const added = [...(event.target.files ?? [])]
          event.target.value = ''
          setDocuments(current => [...current, ...added])
        }}
      />
      {documents.map((file, index) => (
        <p key={`${file.name}-${index}`} className="flex items-center justify-between gap-2 text-sm break-all">
          {file.name}
          <Button size="sm" variant="danger" onClick={() => setDocuments(documents.filter(item => item !== file))}>Видалити</Button>
        </p>
      ))}
    </div>
  )
}

export default AttachmentsField
