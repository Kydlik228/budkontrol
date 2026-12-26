import { useState } from 'react'
import type { FormEvent } from 'react'

// Надсилання форми: блокує повторне натискання і показує помилку.
export function useSubmit(action: () => Promise<void>) {
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault()
    if (loading) return
    setError('')
    setLoading(true)
    try {
      await action()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Щось пішло не так')
    } finally {
      setLoading(false)
    }
  }

  return { error, loading, onSubmit }
}
