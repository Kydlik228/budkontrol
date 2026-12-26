const TOKEN_KEY = 'bkSession'

export const getToken = () => sessionStorage.getItem(TOKEN_KEY)
export const saveToken = (token: string) => sessionStorage.setItem(TOKEN_KEY, token)
export const removeToken = () => sessionStorage.removeItem(TOKEN_KEY)

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const token = getToken()
  if (token) headers['X-Web-Session'] = token

  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      cache: 'no-store',
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError('Немає зв’язку із сервером', 0)
  }

  // Коли бекенд вимкнено, замість JSON приходить порожня відповідь.
  const data = await response.json().catch(() => null)
  if (response.ok) return data
  // Сеанс закінчився: AuthProvider поверне на сторінку входу.
  if (response.status === 401 && token) window.dispatchEvent(new Event('auth:logout'))
  throw new ApiError(data?.error ?? 'Сервер недоступний', response.status)
}

export const apiGet = <T>(path: string) => request<T>('GET', path)
export const apiPost = <T>(path: string, body: unknown) => request<T>('POST', path, body)
