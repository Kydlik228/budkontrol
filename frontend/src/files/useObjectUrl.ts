import { useEffect, useState } from 'react'

// Тимчасова адреса для показу файлу, який ще не надіслано.
export function useObjectUrl(file: Blob) {
  const [url, setUrl] = useState('')

  useEffect(() => {
    const next = URL.createObjectURL(file)
    // Адресу треба створити й звільнити разом, тому вона живе в ефекті.
    // oxlint-disable-next-line react/set-state-in-effect
    setUrl(next)
    return () => URL.revokeObjectURL(next)
  }, [file])

  return url
}
