const TOKEN_KEY = 'bkSession'
const TEST_ROLE_KEY = 'bkRole'

export const getToken = () => sessionStorage.getItem(TOKEN_KEY)
export const saveToken = (token: string) => sessionStorage.setItem(TOKEN_KEY, token)

export function removeToken() {
  sessionStorage.removeItem(TOKEN_KEY)
  sessionStorage.removeItem(TEST_ROLE_KEY)
}

// Роль, яку адміністратор відкрив замість власної.
export const getOpenedRole = () => sessionStorage.getItem(TEST_ROLE_KEY) ?? ''

export function saveOpenedRole(role: string) {
  if (role) sessionStorage.setItem(TEST_ROLE_KEY, role)
  else sessionStorage.removeItem(TEST_ROLE_KEY)
}

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

async function send(method: string, path: string, body?: unknown, keepalive = false): Promise<Response> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const token = getToken()
  if (token) headers['X-Web-Session'] = token
  if (getOpenedRole()) headers['X-Test-Role'] = getOpenedRole()

  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      keepalive,
      cache: 'no-store',
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError('Немає зв’язку із сервером', 0)
  }
  if (response.ok) return response

  // Коли бекенд вимкнено, замість JSON приходить порожня відповідь.
  const data = await response.json().catch(() => null)
  // Сеанс закінчився: AuthProvider поверне на сторінку входу.
  // Токен могли оновити, поки йшов запит: тоді стара відповідь нічого не означає.
  if (response.status === 401 && token && token === getToken()) window.dispatchEvent(new Event('auth:logout'))
  throw new ApiError(data?.error ?? 'Сервер недоступний', response.status)
}

export async function apiGet<T>(path: string): Promise<T> {
  return (await send('GET', path)).json()
}

export async function apiPost<T>(path: string, body: unknown, keepalive = false): Promise<T> {
  return (await send('POST', path, body, keepalive)).json()
}

// Файли теж вимагають сеансу, тому звичайне посилання на них не працює.
export async function apiFile(requestId: number, key: string, inline = false): Promise<Blob> {
  const query = new URLSearchParams({ id: String(requestId), key, ...(inline ? { inline: '1' } : {}) })
  return (await send('GET', `/file?${query}`)).blob()
}
