const TOKEN_KEY = 'bkSession'

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const token = sessionStorage.getItem(TOKEN_KEY)
  if (token) headers['X-Web-Session'] = token

  const response = await fetch(`/api${path}`, {
    method,
    headers,
    cache: 'no-store',
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  // Коли бекенд вимкнено, замість JSON приходить порожня відповідь.
  const data = await response.json().catch(() => null)
  if (!response.ok) throw new ApiError(data?.error ?? 'Сервер недоступний', response.status)
  return data
}

export const apiGet = <T>(path: string) => request<T>('GET', path)
export const apiPost = <T>(path: string, body: unknown) => request<T>('POST', path, body)
