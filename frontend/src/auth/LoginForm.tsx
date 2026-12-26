import type { FormEvent, ReactNode } from 'react'
import Button from '../components/Button'

interface Props {
  title: string
  button: string
  error?: string
  loading?: boolean
  onSubmit: (event: FormEvent) => void
  onRestart?: () => void // повернутися до логіна й пароля
  children: ReactNode
}

// Спільний вигляд усіх кроків входу.
function LoginForm({ title, button, error, loading, onSubmit, onRestart, children }: Props) {
  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4">
      <h1 className="text-2xl font-bold">{title}</h1>
      {children}
      {error && <p role="alert" className="text-danger">{error}</p>}
      <Button type="submit" variant="primary" size="lg" disabled={loading} className="mt-1 w-full">{loading ? 'Зачекайте…' : button}</Button>
      {onRestart && <Button variant="link" onClick={onRestart}>Увійти іншим акаунтом</Button>}
    </form>
  )
}

export default LoginForm
