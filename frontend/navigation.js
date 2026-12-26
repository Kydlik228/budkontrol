import { uiState } from './state.js';
import {
  available,
  canManageProjects,
  due,
  employees,
  hasRole,
  outstanding,
  pending,
  postingEntries,
  refundable,
  scoped,
  status
} from './model.js';
import { $, esc, people, roles } from './format.js';
import { trashItems } from './trash.js';

const icons = {
  trash: '<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"/>',
  dashboard: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  registry: '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 8h8M8 12h8M8 16h6"/>',
  queue: '<path d="M9 11l2 2 4-4M4 5h16v15H4zM8 3v4m8-4v4"/>',
  payments: '<rect x="3" y="5" width="18" height="15" rx="2"/><path d="M3 9h18m-5 6h2"/>',
  issued: '<rect x="3" y="5" width="18" height="15" rx="2"/><path d="M3 9h18m-5 6h2"/>',
  reported: '<path d="M5 3h10l4 4v14H5zM14 3v5h5M8 12h8m-8 4h6"/>',
  reports: '<path d="M5 3h10l4 4v14H5zM14 3v5h5M8 12h8m-8 4h6"/>',
  history: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  projects: '<path d="M3 21V7l9-4v18M12 9h9v12M6 10h3m-3 4h3m-3 4h3m6-5h3m-3 4h3"/>',
  teams: '<path d="M3 21v-4a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4v4M12 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8"/>',
  backup: '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 7h8M8 16h8m-4-7v5"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 1 1 3 3v2m0 3h.01"/>'
};
const headings = {
  dashboard: 'Огляд',
  registry: 'Реєстр заявок',
  closed: 'Закриті заявки',
  trash: 'Кошик',
  queue: 'Погодження заявок',
  payments: 'Оплата для бухгалтерії',
  issued: 'Видано',
  reported: 'Відзвітовано',
  reports: 'Погодження звітів',
  posting: 'Звіти · Облікова програма',
  history: 'Історія операцій',
  projects: 'Об’єкти',
  teams: 'Працівники та доступ',
  backup: 'Резервні копії',
  help: 'Довідка'
};

function navItems() {
  return uiState.role === 'foreman' ? ['dashboard', 'registry', 'reports', 'closed', 'trash', 'help'] : ['dashboard', 'registry', 'closed', ...(hasRole('pto') ? ['queue', 'reports', 'trash'] : []), ...(hasRole('accountant') ? ['payments'] : []), 'posting', 'issued', 'reported', 'history', ...(canManageProjects() ? ['projects'] : []), ...(uiState.role === 'administrator' ? ['teams'] : []), ...(hasRole('manager') ? ['backup'] : []), 'help'];
}

function renderNav() {
  const counts = {
    trash: trashItems().length,
    closed: scoped().filter(r => status(r) === 'closed').length,
    posting: scoped().flatMap(postingEntries).filter(p => !p.posting).length +
      scoped().flatMap(r => r.corrections || []).filter(c => !c.posting).length,
    queue: scoped().filter(r => r.stage === 'new').length,
    payments: scoped().filter(r => r.stage === 'approved' && due(r) > 0).length,
    reports: scoped().filter(r => hasRole('pto') ? pending(r) > 0 : hasRole('accountant') ? refundable(r) > 0 : uiState.role === 'foreman' ? (uiState.role !== 'foreman' || r.own) && available(r) > 0 : outstanding(r) > 0).length
  };
  $('#nav').innerHTML = navItems().map(v => '<button class="nav-btn ' + (uiState.view === v ? 'active' : '') + '" data-view="' + v +
    '"><svg viewBox="0 0 24 24">' +
    icons[v] +
    '</svg>' + (uiState.role === 'foreman' && v === 'registry' ? '' + (uiState.training ? 'Спільні тестові заявки' : 'Мої заявки') + '' : uiState.role === 'foreman' && v === 'reports' ? 'Відзвітуватися' : uiState.role === 'foreman' && v === 'dashboard' ? 'Головна' : headings[v]) + (counts[v] ? ' <span class="count">' + counts[v] + '</span>' : '') +
    '</button>').join('');
  $('#crumb').textContent = uiState.role === 'foreman' ? 'Кабінет виконроба' : headings[uiState.view];
  $('#avatar').textContent = roles[uiState.role][0];
  document.body.dataset.role = uiState.role;
  const person = $('#foremanAccount');
  if (person) {
    person.hidden = true;
    person.disabled = true;
    person.innerHTML = employees().map(n => '<option ' + (n === people.foreman ? 'selected' : '') + '>' + esc(n) + '</option>').join('');
  }
}
const stat = (label, value, small, icon, warn = false) => '<div class="stat ' + (warn ? 'warn' : '') + '"><div class="stat-label">' + label +
  '<span class="stat-icon">' +
  icon +
  '</span></div><div class="stat-value">' +
  value +
  '</div><small>' +
  small +
  '</small></div>';
const heading = (title, desc, btn = '') => '<div class="heading"><div><h1>' + title + '</h1><p>' + desc + '</p></div>' + btn + '</div>';
const newBtn = () => uiState.role === 'foreman' && uiState.view !== 'closed' ? '<button class="btn primary" data-act="newWorks">＋ Заявка на роботи</button>' : '';
export { heading, headings, icons, navItems, newBtn, renderNav };
