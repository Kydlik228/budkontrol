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
  engineer: string
  office_admin: boolean
  tester: boolean // відкрито тестовий кабінет
  training_only: boolean
}

// -- Вхід --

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

export interface AccountSecurity {
  login: string
  two_factor: boolean
  two_factor_required: boolean
}

// -- Заявки --

export type ReceiptType = 'materials' | 'car' | 'generator'
export type Stage = 'new' | 'returned' | 'approved' | 'cancelled'

export interface Attachment {
  key: string
  name: string
  imageType?: string
  digest?: string
}

export interface WorkItem {
  title: string
  unit: string
  quantity: number | null
  price: number | null
}

export interface Receipt {
  amount: number
  note?: string
  photo: Attachment
}

// Відмітка про проведення в обліковій програмі.
export interface Posting {
  date: string
  actor: string
  reference?: string
}

export interface Payment {
  amount: number
  date: string
  method: string
  note: string
}

export interface Refund {
  amount: number
  date: string
  note: string
}

export interface Report {
  id: string
  amount: number
  date: string
  note: string
  state: 'pending' | 'accepted' | 'rejected' | 'moved'
  review: string | null
  comment: string
  files: string[]
  attachments?: Attachment[]
  posting?: Posting
  historical?: boolean
  summaryOnly?: boolean
}

export interface Correction {
  id: string
  kind: string
  detail: string
  reason: string
  actor: string
  date: string
  posting?: Posting
}

export interface HistoryEvent {
  date: string
  actor: string
  role: string
  action: string
}

// Дані заявок, перенесених зі старої таблиці Excel.
export interface Legacy {
  sourceNumber: string | number
  sourcePaid: number
  sourceReported: number
  sourceOutstanding: number
  sourceDue: number
  sourceReportDetailTotal?: number
  reportDifference?: number
  reportAdjustment?: number
  approvalAdjustment?: number
  missingRequired?: boolean
}

export interface Request {
  id: number
  version: number
  kind?: 'receipt'
  receiptType?: ReceiptType
  project: string
  person: string
  engineer?: string
  team: string // головний інженер, обчислюється під час завантаження
  own: boolean
  title: string
  unit?: string
  quantity?: number
  amount: number
  approved: number
  stage: Stage
  created: string
  due: string
  executor: string
  description: string
  note: string
  review: string | null
  workItems?: WorkItem[]
  workFlags?: number[] // номери робіт із зауваженнями ВТВ
  receipts?: Receipt[]
  files: string[]
  attachments?: Attachment[]
  payments: Payment[]
  reports: Report[]
  refunds: Refund[]
  corrections?: Correction[]
  history: HistoryEvent[]
  posting?: Posting
  legacy?: Legacy
  cancelledAt?: string
  cancelledBy?: string
  cancelledByRole?: string
  restoreUntil?: string | null
}

// -- Кабінет --

export interface Project {
  name: string
  engineer?: string
  addedBy?: string
  date?: string
}

export interface DirectoryItem {
  name: string
  engineer: string
}

export interface Member {
  name: string
  role: string
  active: boolean
}

export interface StaffPerson {
  id: number
  name: string
  role: string
  engineer: string
  requested: string
  admin: boolean
  locked: boolean
  login: string
  two_factor: boolean
  telegram: boolean
}

export interface Contact {
  id: string
  name: string
  username: string
}

export interface Office {
  user: User
  requests: Request[]
  projects: Project[]
  directory: DirectoryItem[]
  members?: Member[]
  staff?: StaffPerson[]
  contacts: Contact[]
}
