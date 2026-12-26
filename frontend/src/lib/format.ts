const KYIV = 'Europe/Kyiv'

const moneyFormat = new Intl.NumberFormat('uk-UA', { maximumFractionDigits: 2 })
const quantityFormat = new Intl.NumberFormat('uk-UA', { maximumFractionDigits: 12 })
const dateFormat = new Intl.DateTimeFormat('uk-UA', {
  day: '2-digit', month: '2-digit', year: 'numeric', timeZone: KYIV,
})
const timeFormat = new Intl.DateTimeFormat('uk-UA', {
  day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit', timeZone: KYIV,
})

export const money = (value: number) => `${moneyFormat.format(value)} ₴`

export const formatQuantity = (value?: number | null) =>
  value && Number.isFinite(value) && value > 0 ? quantityFormat.format(value) : '—'

export const formatDate = (value?: string | null) =>
  value ? dateFormat.format(new Date(value.length === 10 ? `${value}T12:00:00Z` : value)) : '—'

export const formatTime = (value?: string | null) => (value ? timeFormat.format(new Date(value)) : '—')

// Сьогоднішня дата за Києвом у форматі РРРР-ММ-ДД, як її чекає поле дати.
export const today = () => new Date().toLocaleDateString('sv-SE', { timeZone: KYIV })
