const ROLE = {
  administrator: 'Адміністратор',
  foreman: 'Прораб',
  pto: 'ПТО',
  accountant: 'Бухгалтерія',
  manager: 'Керуючий (ГІП)',
  engineerS: 'Гол. інженер · Саша',
  engineerO: 'Гол. інженер · Олег'
};
const teams = ['Саша', 'Олег'],
  money = n => new Intl.NumberFormat('uk-UA', {
    maximumFractionDigits: 2
  }).format(n) + ' ₴',
  now = () => new Date().toISOString();
const today = () => new Date().toLocaleDateString('sv-SE', {
  timeZone: 'Europe/Kyiv'
});
export class Fail extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}
const fail = (s, m) => {
  throw new Fail(s, m);
};
const ok = (v, status = 200) => new Response(JSON.stringify(v), {
  status,
  headers: {
    'content-type': 'application/json; charset=utf-8',
    'cache-control': 'no-store',
    'x-content-type-options': 'nosniff'
  }
});
const str = (v, max = 1000, required = false) => {
  if (typeof v !== 'string') v = '';
  v = v.trim();
  if (v.length > max || required && !v) fail(400, 'Перевірте заповнення полів.');
  return v;
};
const normEmail = v => str(v, 254, true).toLowerCase();
const cents = v => {
  if (typeof v !== 'number' || !Number.isFinite(v) || v < 0 || v > 1000000000 || Math.abs(v * 100 - Math.round(v * 100)) > 0.00001) fail(400, 'Некоректна грошова сума.');
  return Math.round(v * 100);
};
const total = a => a.reduce((s, x) => s + cents(x.amount), 0);
const amount = (r, max) => {
  let n = cents(r);
  if (n <= 0 || n > max) fail(400, 'Сума перевищує допустимий залишок або дорівнює нулю.');
  return n / 100;
};
const date = v => {
  if (typeof v !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(v) || !Number.isFinite(Date.parse(v)) || new Date(v).toISOString().slice(0, 10) !== v) fail(400, 'Некоректна дата.');
  return v;
};
const all = async q => (await q.all()).results;
const decode = row => ({
  ...JSON.parse(row.record),
  id: row.id,
  version: row.version
});
const canManage = u => ['administrator', 'manager', 'pto'].includes(u.role);
const canProjects = u => canManage(u) || ['engineerS', 'engineerO'].includes(u.role);
const engineer = u => u.role === 'engineerS' ? 'Саша' : u.role === 'engineerO' ? 'Олег' : null;
const canRead = (u, row) => u.role === 'foreman' ? row.creator_email === u.email : engineer(u) ? row.engineer === engineer(u) : true;
const actorName = u => u.ownerMode ? u.role === 'foreman' ? 'Керівник (від імені прораба ' + u.name + ')' : 'Керівник (режим ' + ROLE[u.role] + ')' : u.name;
const isReceipt = r => r?.kind === 'receipt';
const RECEIPT_TYPES = Object.freeze({
  materials: 'Відшкодування матеріалів',
  car: 'Відшкодування заправки авто',
  generator: 'Відшкодування витрат на генератор'
});
const receiptLabel = r => Object.hasOwn(RECEIPT_TYPES, r?.receiptType) ? RECEIPT_TYPES[r.receiptType] : 'Відшкодування чеків';
const worksOf = r => isReceipt(r) ? [] : Array.isArray(r?.workItems) && r.workItems.length ? r.workItems : r?.title ? [{
  title: r.title,
  unit: r.unit || '',
  quantity: r.quantity ?? null,
  price: null
}] : [];
export {
  RECEIPT_TYPES,
  ROLE,
  actorName,
  amount,
  canRead,
  cents,
  date,
  fail,
  money,
  now,
  receiptLabel,
  str,
  teams,
  today,
  total,
  worksOf
};
