import { useEffect, useState } from 'react'
import { apiPost } from '../api'
import Notice from '../components/Notice'

const CHECK_MS = 5000

interface Props {
  kind: 'request' | 'project'
  id: number | string
}

// Поки форма відкрита, повідомляє про це інших і показує, хто ще редагує той самий запис.
function EditingNotice({ kind, id }: Props) {
  const [text, setText] = useState('')

  useEffect(() => {
    const editor = { kind, id, tab: crypto.randomUUID() }
    let active = true

    const check = async () => {
      let message = ''
      try {
        const { names } = await apiPost<{ names: string[] }>('/editors', editor)
        if (names.length) {
          message = `⚠️ Зараз ${names.length === 1 ? 'редагує' : 'редагують'}: ${names.join(', ')}. Перед збереженням узгодьте зміни.`
        }
      } catch {
        message = 'Не вдалося перевірити, хто ще редагує запис.'
      }
      if (active) setText(message)
    }
    const leave = () => {
      apiPost('/editors', { ...editor, leave: true }, true).catch(() => {})
    }

    check()
    const timer = setInterval(check, CHECK_MS)
    window.addEventListener('pagehide', leave)
    return () => {
      active = false
      clearInterval(timer)
      window.removeEventListener('pagehide', leave)
      leave()
    }
  }, [kind, id])

  return text ? <div role="status"><Notice tone="warning">{text}</Notice></div> : null
}

export default EditingNotice
