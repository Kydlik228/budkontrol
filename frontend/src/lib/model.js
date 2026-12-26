import { uiState } from '../state.js';
import { round } from './format.js';

const hasRole = r => uiState.role === r || uiState.role === 'administrator';

const ENGINEERS = ['Саша', 'Олег'];

const teamLabel = e => e === 'Олег' ? 'Олег Шалун' : e === 'Обидва' ? 'Обидві команди' : e || 'Не призначено';

function requestPayload(action, r, fields = {}) {
  return {
    action,
    ...(r ? {
      id: r.id,
      version: r.version
    } : {}),
    ...fields
  };
}

const canManageProjects = () => ['administrator', 'manager', 'pto', 'engineerS', 'engineerO'].includes(uiState.role);

const activeEngineer = () => uiState.role === 'engineerS' ? 'Саша' : uiState.role === 'engineerO' ? 'Олег' : null;

const teamClass = e => e === 'Саша' ? 'team-sasha' : e === 'Олег' ? 'team-oleg' : 'team-other';

const quantityFmt = n => Number.isFinite(n) && n > 0 ? new Intl.NumberFormat('uk-UA', {
  maximumFractionDigits: 12
}).format(n) : '—';

const WORK_LIMIT = 15;

const isReceipt = r => r?.kind === 'receipt';

const RECEIPT_TYPES = Object.freeze({
  materials: 'Відшкодування матеріалів',
  car: 'Відшкодування заправлення авто',
  generator: 'Відшкодування витрат на генератор'
});

const receiptLabel = r => Object.hasOwn(RECEIPT_TYPES, r?.receiptType) ? RECEIPT_TYPES[r.receiptType] : 'Відшкодування чеків';

const postingEntries = r => isReceipt(r) ? r.stage === 'approved' ? [r] : [] : r.reports.filter(x => x.state === 'accepted');

// An approved receipt claim itself is the report. One entry, independent of payment and of the accounting confirmation.
const reportEntries = r => isReceipt(r) ? r.stage === 'approved' ? [{
  id: 'receipt',
  amount: r.approved,
  date: r.review || '',
  review: r.review || '',
  state: 'accepted',
  note: receiptLabel(r) + ' · автоматичний звіт',
  comment: r.note || '',
  files: r.files || [],
  attachments: r.attachments || [],
  posting: r.posting
}] : [] : r.reports;

const worksOf = r => isReceipt(r) ? [] : Array.isArray(r?.workItems) && r.workItems.length ? r.workItems : r?.title ? [{
  title: r.title,
  unit: r.unit || '',
  quantity: r.quantity ?? null,
  price: null
}] : [];

function postingBadge(r) {
  const a = postingEntries(r);
  if (!a.length) return '';
  const n = a.filter(x => x.posting).length;
  return '<span class="posting-status ' + (n === a.length ? 'posted' : 'waiting') + '">' + (n === a.length ? 'Облік: проведено' : n ? 'Облік: ' + n + '/' + a.length : 'Облік: очікує') +
    '</span>';
}

const engineerOf = r => r.engineer && ENGINEERS.includes(r.engineer) ? r.engineer : uiState.directory.find(x => x.name === r.person)?.engineer || 'Не призначено';

const employees = () => [...new Set([...uiState.directory.map(x => x.name), ...uiState.requests.map(r => r.person)])];

const sortDirection = () => uiState.numberOrder || (uiState.view === 'payments' ? 'asc' : 'desc');

const requestNumberSort = (a, b) => {
  const x = String(a.legacy?.sourceNumber ?? a.id),
    y = String(b.legacy?.sourceNumber ?? b.id),
    xn = Number(x),
    yn = Number(y);
  const diff = Number.isFinite(xn) && Number.isFinite(yn) ? xn - yn : x.localeCompare(y, 'uk', {
    numeric: true
  });
  return (sortDirection() === 'asc' ? 1 : -1) * (diff || a.id - b.id);
};

const teamSort = (a, b) => {
  let ix = n => {
    let i = uiState.directory.findIndex(x => x.name === n);
    return i < 0 ? 9999 : i;
  };
  return ix(a.person) - ix(b.person) || a.person.localeCompare(b.person, 'uk') || requestNumberSort(a, b);
};

function numberSortControl() {
  return '<select id="numberSort" aria-label="Сортування за номером"><option value="asc" ' + (sortDirection() === 'asc' ? 'selected' : '') +
    '>№ від меншого до більшого</option><option value="desc" ' + (sortDirection() === 'desc' ? 'selected' : '') +
    '>№ від більшого до меншого</option></select>';
}

const filterProjects = () => [...new Set([...uiState.projects, ...uiState.requests.map(r => r.project)])].sort((a, b) => a.localeCompare(b, 'uk'));

const projectChoices = r => [...new Set([...uiState.projects, ...(r?.project ? [r.project] : [])])];

const requestNo = r => r.legacy ? r.legacy.sourceNumber + ' · Excel' : r.id;

const sum = a => round(a.reduce((s, x) => s + x, 0)),
  paid = r => sum(r.payments.map(x => x.amount)),
  reported = r => r.legacy ? round(r.legacy.sourceReported + (r.legacy.reportAdjustment || 0) +
    sum(r.reports.filter(x => x.state === 'accepted' && !x.historical).map(x => x.amount))) : isReceipt(r) ? r.stage === 'approved' ? r.approved : 0 : sum(r.reports.filter(x => x.state === 'accepted').map(x => x.amount)),
  pending = r => sum(r.reports.filter(x => x.state === 'pending').map(x => x.amount)),
  refunded = r => sum(r.refunds.map(x => x.amount)),
  outstanding = r => r.legacy ? round(r.legacy.sourceOutstanding + paid(r) - r.legacy.sourcePaid - (reported(r) - r.legacy.sourceReported) - refunded(r)) : Math.max(0, round(paid(r) - reported(r) - refunded(r))),
  available = r => r.legacy?.missingRequired ? 0 : r.legacy ? Math.max(0, round(Math.max(r.approved, paid(r)) - reported(r) - pending(r) - refunded(r) - Math.max(0, r.legacy.sourcePaid - r.legacy.sourceReported - r.legacy.sourceOutstanding))) : !isReceipt(r) && r.stage === 'approved' ? Math.max(0, round(r.approved - reported(r) - pending(r) - refunded(r))) : 0,
  refundable = r => r.legacy?.missingRequired ? 0 : r.legacy ? Math.max(0, round(outstanding(r) - pending(r))) : !isReceipt(r) && r.stage === 'approved' ? Math.max(0, round(paid(r) - reported(r) - pending(r) - refunded(r))) : 0,
  due = r => r.legacy ? round(r.legacy.sourceDue + (r.legacy.approvalAdjustment || 0) + r.legacy.sourcePaid - paid(r)) : round(r.approved - paid(r));

function status(r) {
  if (r.stage === 'cancelled') return 'cancelled';
  if (r.stage === 'approved' && (due(r) < 0 || reported(r) + pending(r) + refunded(r) > r.approved + 0.001 && !r.legacy)) return 'reconcile';
  if (r.legacy?.missingRequired || r.legacy && (due(r) < 0 || outstanding(r) < 0)) return 'reconcile';
  if (r.stage === 'new') return 'new';
  if (r.stage === 'returned') return 'returned';
  if (pending(r) > 0) return 'report';
  if (due(r) === 0 && outstanding(r) === 0 && paid(r) > 0) return postingEntries(r).some(x => !x.posting) ? 'oneC' : 'closed';
  if (paid(r) === 0) return 'approved';
  if (due(r) > 0) return 'partial';
  if (reported(r) > 0 || refunded(r) > 0) return 'balance';
  return 'paid';
}

const statuses = {
  cancelled: 'Відкликано',
  reconcile: 'Потрібна звірка',
  new: 'На погодженні',
  returned: '❗ На доопрацюванні',
  approved: 'Очікує оплати',
  partial: 'Частково оплачено',
  paid: 'Оплачено · під звітом',
  report: 'Звіт на перевірці',
  balance: 'Залишок під звітом',
  closed: 'Закрито',
  oneC: 'Оплачено · очікує проведення'
};

const badge = r => (uiState.training ? '<span class="test-tag">ТЕСТ</span> ' : '') + '<span class="badge ' + status(r) + '">' +
  statuses[status(r)] +
  '</span>' + (status(r) === 'oneC' ? '' : postingBadge(r));

const scoped = () => uiState.requests.filter(r => r.stage !== 'cancelled');

const canForemanEdit = r => uiState.role === 'foreman' && r.own && ['new', 'returned'].includes(r.stage) && r.approved === 0 && !r.payments.length && !r.reports.length && !r.refunds.length && !r.posting;

function foremanDraftActions(r, mini = false) {
  if (!canForemanEdit(r)) return '';
  const c = mini ? ' mini' : '';
  return '<button class="btn primary' + c + '" data-act="edit" data-id="' + r.id + '">' + (r.stage === 'returned' ? 'Виправити' : 'Редагувати') +
    '</button><button class="btn danger' +
    c +
    '" data-act="cancelRequest" data-id="' +
    r.id +
    '">Видалити</button>';
}

const filtered = arr => arr.filter(r => (!uiState.projectFilter || r.project === uiState.projectFilter) && (!uiState.statusFilter || status(r) === uiState.statusFilter) && (!uiState.personFilter || r.person === uiState.personFilter) && (!uiState.engineerFilter || engineerOf(r) === uiState.engineerFilter) && (!uiState.query || [r.id, requestNo(r), r.project, r.title, r.person, ...worksOf(r).flatMap(w => [w.title, w.unit])].some(v => String(v).toLowerCase().includes(uiState.query.toLowerCase()))));

export {
  ENGINEERS,
  RECEIPT_TYPES,
  WORK_LIMIT,
  activeEngineer,
  available,
  badge,
  canForemanEdit,
  canManageProjects,
  due,
  employees,
  engineerOf,
  filterProjects,
  filtered,
  foremanDraftActions,
  hasRole,
  isReceipt,
  numberSortControl,
  outstanding,
  paid,
  pending,
  postingBadge,
  postingEntries,
  projectChoices,
  quantityFmt,
  receiptLabel,
  refundable,
  reportEntries,
  reported,
  requestNo,
  requestNumberSort,
  requestPayload,
  scoped,
  status,
  statuses,
  sum,
  teamClass,
  teamLabel,
  teamSort,
  worksOf
};
