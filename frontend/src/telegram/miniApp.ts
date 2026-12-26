import { removeToken } from '../api'

interface TelegramWebApp {
  ready: () => void
  expand: () => void
  close: () => void
  openTelegramLink?: (url: string) => void
}

declare global {
  interface Window {
    Telegram?: { WebApp?: TelegramWebApp }
  }
}

const SDK_URL = 'https://telegram.org/js/telegram-web-app.js'
const SDK_TIMEOUT = 5000
const DATA_KEY = 'bkMiniData'

// Telegram передає підписані дані після # лише під час відкриття. Далі адресу змінює роутер, тому зберігаємо їх.
const launchData = new URLSearchParams(location.hash.slice(1)).get('tgWebAppData')
const previousData = sessionStorage.getItem(DATA_KEY)

export const initData = launchData ?? previousData ?? ''
export const inMiniApp = !!initData

function loadSdk() {
  return new Promise<void>(resolve => {
    const script = document.createElement('script')
    script.src = SDK_URL
    script.onload = () => resolve()
    // Без бібліотеки Telegram сайт теж працює, лише не розгортається на весь екран.
    script.onerror = () => resolve()
    setTimeout(resolve, SDK_TIMEOUT)
    document.head.append(script)
  })
}

// Викликається до першого показу сторінки.
export async function startMiniApp() {
  if (!inMiniApp) return
  if (launchData && launchData !== previousData) {
    // Застосунок відкрили знову, можливо, з іншого акаунта Telegram.
    removeToken()
    sessionStorage.setItem(DATA_KEY, launchData)
  }
  await loadSdk()
  window.Telegram?.WebApp?.ready()
  window.Telegram?.WebApp?.expand()
}

let loggedOut = false

export const canLoginByTelegram = () => inMiniApp && !loggedOut

// Після виходу застосунок закривається. Якщо не вийшло, Telegram не має одразу впустити людину знову.
export function closeMiniApp() {
  loggedOut = true
  sessionStorage.removeItem(DATA_KEY)
  window.Telegram?.WebApp?.close()
}

// Чат відкриваємо засобами Telegram, інакше посилання відкрилося б у браузері.
export function openTelegramChat(url: string) {
  const app = window.Telegram?.WebApp
  if (!inMiniApp || !app?.openTelegramLink || !url.startsWith('https://t.me/')) return false
  app.openTelegramLink(url)
  return true
}

// Під цією назвою запам'ятовуємо пристрій, адже логіна тут не вводять.
export function miniAppAccount() {
  const user = JSON.parse(new URLSearchParams(initData).get('user') ?? '{}') as { id?: number }
  return `tg${user.id ?? ''}`
}
