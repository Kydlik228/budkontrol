import { useCallback, useState } from 'react'
import type { Request } from '../types'

export interface PaymentDraft {
  amount: string
  full: boolean // видати весь залишок
  request: Request // заявка на момент, коли почали вводити суму
}

export type PaymentDrafts = Record<number, PaymentDraft>

// Суми зі списку оплат, які ще не записано. Живуть, поки відкрито кабінет.
export function usePaymentDrafts() {
  const [paymentDrafts, setPaymentDrafts] = useState<PaymentDrafts>({})

  const setPaymentDraft = useCallback((id: number, draft: PaymentDraft | null) => {
    setPaymentDrafts(current => {
      const next = { ...current }
      if (draft && (draft.amount || draft.full)) next[id] = draft
      else delete next[id]
      return next
    })
  }, [])

  const clearPaymentDrafts = useCallback(() => setPaymentDrafts({}), [])
  return { paymentDrafts, setPaymentDraft, clearPaymentDrafts }
}
