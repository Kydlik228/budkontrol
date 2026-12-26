export const NOTIFY_EVENT = 'app:notify'

// Коротке повідомлення внизу екрана, його показує компонент Toast.
export function notify(message: string) {
  window.dispatchEvent(new CustomEvent(NOTIFY_EVENT, { detail: message }))
}
