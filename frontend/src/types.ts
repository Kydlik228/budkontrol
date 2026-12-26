export type Role =
  | 'administrator'
  | 'manager'
  | 'engineerS'
  | 'engineerO'
  | 'pto'
  | 'accountant'
  | 'foreman'

export interface User {
  tg_id: number
  name: string
  role: Role
}

export interface TwoFactorSetup {
  secret: string
  qr: string // готовий SVG
}

// Відповідь на кожен крок входу: або token, або step і ticket для наступного кроку.
export interface LoginResult {
  token?: string
  step?: 'code' | 'password' | 'setup'
  ticket?: string
  setup?: TwoFactorSetup
  recovery_codes?: string[]
  device?: string
}
