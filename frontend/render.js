import { uiState } from './state.js';
import { heading, headings, navItems, newBtn, renderNav } from './navigation.js';
import { canManageProjects, due, filtered, hasRole, scoped, sum } from './model.js';
import { $, esc, money, now, people, roles } from './format.js';
import { projectsPage, setupProjectForm } from './projects.js';
import { paymentOverview, paymentPage, paymentRows } from './payments.js';
import { teamPage } from './staff.js';
import { postingGroups, postingPage, ptoReportsPage, refreshPostingRows } from './posting.js';
import { backupPage } from './exports.js';
import {
  foremanHome,
  foremanReports,
  groupedRows,
  help,
  ledger,
  ledgerBody,
  ledgerRows,
  metrics,
  operationHistory,
  registry,
  viewRequests
} from './registry.js';
import { refresh } from './session.js';

import { trashPage } from './trash.js';

function renderPage(records, titles, descriptions) {
  const { view, role, training } = uiState;
  const myRequests = training ? 'Спільні тестові заявки' : 'Мої заявки';
  if (view === 'trash') return trashPage();
  if (view === 'projects' && canManageProjects()) return projectsPage();
  if (view === 'payments' && hasRole('accountant')) return paymentPage();
  if (view === 'teams' && role === 'administrator') return teamPage();
  if (view === 'posting' && role !== 'foreman') return postingPage(filtered(records));
  if (view === 'reports' && hasRole('pto')) return ptoReportsPage(filtered(records));
  if (view === 'backup' && hasRole('manager')) return backupPage();
  if (role === 'foreman' && view === 'dashboard') return foremanHome(records);
  if (role === 'foreman' && view === 'reports') return foremanReports(records);
  if (view === 'issued' || view === 'reported') return ledger(view, filtered(records));
  if (view === 'dashboard') {
    return heading(titles[role], descriptions[role], newBtn()) +
      metrics(records) + registry('Загальний реєстр заявок');
  }
  if (view === 'history') {
    return heading(headings[view], 'Повна історія доступних операцій') +
      operationHistory(uiState.requests);
  }
  if (view === 'help') return heading(headings[view], 'Правила користування системою') + help();

  const subtitles = {
    closed: 'Повністю оплачені та закриті заявки',
    queue: 'Нові заявки, що потребують рішення ВТВ',
    payments: 'Погоджені заявки та фактичні платежі',
    reports: 'Звіти та залишки до звітування'
  };
  const title = view === 'registry' && role === 'foreman' ? myRequests : headings[view];
  return heading(title, subtitles[view] || 'Фінансові операції за об’єктами', newBtn()) +
    registry(view === 'closed' ? 'Закриті заявки' : 'Заявки');
}

function render() {
  document.body.classList.toggle('foreman-mode', uiState.role === 'foreman');
  document.body.classList.toggle('request-list-mode', uiState.role === 'foreman' && uiState.requestLayout === 'list');
  renderNav();
  const a = scoped(),
    titles = {
      administrator: 'Робочі заявки',
      manager: 'Фінансовий контроль',
      foreman: 'Мій робочий кабінет',
      pto: 'Кабінет ВТВ',
      accountant: 'Кабінет бухгалтерії',
      engineerS: 'Головний інженер · Саша',
      engineerO: 'Головний інженер · Олег Шалун'
    },
    desc = {
      administrator: 'Заявки, об’єкти, оплати та працівники',
      manager: 'Загальний стан фінансів та заявок по об’єктах',
      foreman: 'Заявки, оплати та звітування за отримані кошти',
      pto: 'Перевірка заявок і звітів виконробів',
      accountant: 'Контроль фактичних видач і залишків до оплати',
      engineerS: 'Заявки вашої команди та об’єкти',
      engineerO: 'Заявки вашої команди та об’єкти'
    };
  $('#content').innerHTML = '<div class="banner"><div><strong>' + esc(uiState.currentUser?.name || '') + ' · ' +
    esc(roles[uiState.role]) + (uiState.role === 'foreman' && uiState.currentUser?.owner ? ' · ' + esc(uiState.currentUser.engineer) : '') +
    '</strong> · ' + (uiState.currentUser?.ownerMode ? uiState.role === 'foreman' ? 'Режим власника — ви дієте від імені обраного виконроба, автор дії — керівник' : 'Режим власника — дії записуються від вашого імені' : uiState.training ? 'Тестовий реєстр' : 'Робочий реєстр') +
    '</div><button id="refreshState">Оновити дані</button></div>' + renderPage(a, titles, desc);
  $('#numberSort')?.addEventListener('change', e => {
    if (!['asc', 'desc'].includes(e.target.value)) return;
    uiState.numberOrder = e.target.value;
    try {
      localStorage.setItem('budkontrolNumberOrder', uiState.numberOrder);
    } catch {}
    if (uiState.role === 'foreman' && uiState.view === 'reports') render();
    else refreshRows();
  });
  $('#search')?.addEventListener('input', e => {
    uiState.query = e.target.value;
    refreshRows();
  });
  $('#objectFilter')?.addEventListener('change', e => {
    uiState.projectFilter = e.target.value;
    refreshRows();
  });
  $('#statusFilter')?.addEventListener('change', e => {
    uiState.statusFilter = e.target.value;
    refreshRows();
  });
  $('#personFilter')?.addEventListener('change', e => {
    uiState.personFilter = e.target.value;
    refreshRows();
  });
  $('#engineerFilter')?.addEventListener('change', e => {
    uiState.engineerFilter = e.target.value;
    refreshRows();
  });
  $('#paymentDate')?.addEventListener('change', e => {
    uiState.paymentDate = e.target.value;
  });
  $('#refreshState')?.addEventListener('click', async () => {
    if (uiState.busy) return;
    try {
      await refresh(true);
      notify('Дані оновлено.');
    } catch (e) {
      notify(e.message);
    }
  });
  setupProjectForm();
}

function refreshRows() {
  if (uiState.view === 'posting') {
    refreshPostingRows(filtered(scoped()));
    return;
  }
  if (uiState.view === 'reports' && hasRole('pto')) {
    $('#rows').innerHTML = postingGroups(filtered(scoped()).flatMap(r => r.reports.filter(p => p.state === 'pending').map(p => ({
      r,
      p
    }))), true);
    return;
  }
  if (uiState.view === 'issued' || uiState.view === 'reported') {
    const rows = ledgerRows(uiState.view);
    $('#rows').innerHTML = ledgerBody(uiState.view, rows);
    $('#rowCount').textContent = rows.length + ' операцій';
    return;
  }
  let a = filtered(viewRequests());
  if (uiState.view === 'payments' && hasRole('accountant')) {
    $('#rows').innerHTML = paymentRows(a);
    $('#rowCount').textContent = a.length + ' заявок';
    $('#paymentTotal').textContent = money(sum(a.map(due)));
    $('#payOverview').innerHTML = paymentOverview(a);
    return;
  }
  if (uiState.view === 'payments' && $('.pay-summary-grid')) {
    $('.pay-summary-grid').innerHTML = [...new Set(a.map(r => r.person))].map(p => '<div class="pay-sum"><span>' + esc(p) + '</span><b>' + money(sum(a.filter(r => r.person === p).map(due))) +
      '</b></div>').join('') +
      '<div class="pay-sum total"><span>Всього</span><b>' +
      money(sum(a.map(due))) +
      '</b></div>';
  }
  $('#rows').innerHTML = groupedRows(a);
  $('#rowCount').textContent = a.length + ' заявок';
}

function notify(message) {
  $('#toast').textContent = message;
  $('#toast').classList.add('show');
  clearTimeout(uiState.toastTimer);
  uiState.toastTimer = setTimeout(() => $('#toast').classList.remove('show'), 3500);
}

function go(v) {
  uiState.view = navItems().includes(v) ? v : 'dashboard';
  uiState.projectFilter = uiState.statusFilter = uiState.personFilter = uiState.engineerFilter = uiState.query = '';
  $('.sidebar').classList.remove('open');
  render();
}

function log(r, action) {
  r.history.push({
    date: now(),
    actor: people[uiState.role],
    role: roles[uiState.role],
    action
  });
}
export { go, notify, render };
