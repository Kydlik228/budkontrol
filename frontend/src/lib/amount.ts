import { round } from './finance'
import { money } from './format'

export function parseAmount(value: string, max: number) {
  const amount = round(Number(value))
  if (!(amount > 0 && amount <= max)) throw new Error(`Сума має бути від 0,01 до ${money(max)}`)
  return amount
}
