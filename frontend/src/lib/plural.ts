const rules = new Intl.PluralRules('uk')

// count(2, 'заявка', 'заявки', 'заявок') → «2 заявки»
export function count(value: number, one: string, few: string, many: string) {
  const form = rules.select(value)
  return `${value} ${form === 'one' ? one : form === 'few' ? few : many}`
}

export const countRequests = (value: number) => count(value, 'заявка', 'заявки', 'заявок')
export const countReceipts = (value: number) => count(value, 'чек', 'чеки', 'чеків')
export const countOperations = (value: number) => count(value, 'операція', 'операції', 'операцій')
