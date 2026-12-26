// Налаштування вигляду, які браузер пам'ятає між відвідуваннями.
export function readSetting(key: string): string {
  try {
    return localStorage.getItem(key) ?? ''
  } catch {
    return ''
  }
}

export function saveSetting(key: string, value: string) {
  try {
    localStorage.setItem(key, value)
  } catch {
    // Браузер заборонив сховище: налаштування діятиме до закриття сторінки.
  }
}
