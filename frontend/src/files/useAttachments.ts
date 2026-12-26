import { useState } from 'react'

// Фото й документи, які додають до заявки або звіту.
export function useAttachments() {
  const [photos, setPhotos] = useState<File[]>([])
  const [documents, setDocuments] = useState<File[]>([])
  const [reading, setReading] = useState(false)

  const getFiles = () => {
    if (reading) throw new Error('Дочекайтеся завершення обробки фото.')
    return [...documents, ...photos]
  }
  return { photos, setPhotos, documents, setDocuments, setReading, getFiles }
}

export type Attachments = ReturnType<typeof useAttachments>
