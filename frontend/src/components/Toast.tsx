import { useEffect, useState } from 'react'
import { NOTIFY_EVENT } from '../lib/notify'

const VISIBLE_MS = 3500

function Toast() {
  const [message, setMessage] = useState('')

  useEffect(() => {
    let timer: number
    const show = (event: Event) => {
      setMessage((event as CustomEvent<string>).detail)
      clearTimeout(timer)
      timer = window.setTimeout(() => setMessage(''), VISIBLE_MS)
    }
    window.addEventListener(NOTIFY_EVENT, show)
    return () => {
      clearTimeout(timer)
      window.removeEventListener(NOTIFY_EVENT, show)
    }
  }, [])

  return (
    <div role="status" className="pointer-events-none fixed right-5 bottom-5 z-50 max-w-[calc(100%-40px)]">
      {message && <p className="rounded-lg bg-[#163e35] px-5 py-4 text-white shadow-lg">{message}</p>}
    </div>
  )
}

export default Toast
