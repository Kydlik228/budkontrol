import { useEffect, useState } from 'react'
import { apiGet } from '../api'
import { useAuth } from '../auth/AuthContext'
import Button from '../components/Button'
import { ROLE_LABELS } from '../roles'
import type { User } from '../types'

// Тимчасова сторінка після входу. Її замінить кабінет із меню за роллю.
function HomePage() {
  const { logout } = useAuth()
  const [user, setUser] = useState<User | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    apiGet<{ user: User }>('/office')
      .then(office => setUser(office.user))
      .catch((err: Error) => setError(err.message))
  }, [])

  return (
    <section className="mx-auto flex max-w-md flex-col gap-4 rounded-[20px] bg-white p-7 shadow-[0_12px_50px_#12284918]">
      <h1 className="text-2xl font-bold">{user ? user.name : 'Завантаження…'}</h1>
      {user && <p className="text-muted">{ROLE_LABELS[user.role]}</p>}
      {error && <p role="alert" className="text-danger">{error}</p>}
      <Button onClick={logout}>Вийти</Button>
    </section>
  )
}

export default HomePage
