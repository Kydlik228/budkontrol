import { useEffect, useState } from 'react'
import { apiGet } from '../api'

interface Health {
  ok: boolean
  database: string
}

// Тимчасова сторінка: показує, що React бачить бекенд. Її замінить вхід.
function HomePage() {
  const [status, setStatus] = useState('Перевіряю сервер…')

  useEffect(() => {
    apiGet<Health>('/health')
      .then(health => setStatus(`Сервер працює, база: ${health.database}`))
      .catch((error: Error) => setStatus(error.message))
  }, [])

  return (
    <section className="mx-auto max-w-md rounded-lg bg-white p-6 shadow">
      <h1 className="text-2xl font-bold">React працює</h1>
      <p className="mt-2 text-slate-600">{status}</p>
    </section>
  )
}

export default HomePage
