// Ключ запам'ятованого пристрою. З ним 30 днів не питають код.
const storageKey = (login: string) => `bkDevice:${login.trim().toLowerCase()}`

export function readDevice(login: string): string {
  try {
    return localStorage.getItem(storageKey(login)) ?? ''
  } catch {
    return ''
  }
}

export function saveDevice(login: string, device: string) {
  try {
    localStorage.setItem(storageKey(login), device)
  } catch {
    // Браузер заборонив сховище: код питатимуть щоразу.
  }
}
