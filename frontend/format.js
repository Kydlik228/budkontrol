const $ = s => document.querySelector(s),
  money = n => new Intl.NumberFormat('uk-UA', {
    maximumFractionDigits: 2
  }).format(n) + ' ₴',
  esc = x => String(x ?? '').replace(/[&<>"']/g, c => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
  })[c]),
  round = n => Math.round(n * 100) / 100;
const roles = {
    administrator: 'Адміністратор',
    manager: 'Керуючий (ГІП)',
    engineerS: 'ГІП · Саша',
    engineerO: 'ГІП · Олег',
    pto: 'ПТО',
    accountant: 'Бухгалтер',
    foreman: 'Прораб'
  },
  people = {};
const today = () => new Date().toLocaleDateString('sv-SE', {
    timeZone: 'Europe/Kyiv'
  }),
  now = () => new Date().toISOString(),
  dateFmt = s => s ? new Intl.DateTimeFormat('uk-UA', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    timeZone: 'Europe/Kyiv'
  }).format(new Date(s.length === 10 ? s + 'T12:00:00Z' : s)) : '—',
  timeFmt = s => s ? new Intl.DateTimeFormat('uk-UA', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Europe/Kyiv'
  }).format(new Date(s)) : '—',
  day = d => String(d);
export { $, dateFmt, esc, money, now, people, roles, round, timeFmt, today };
