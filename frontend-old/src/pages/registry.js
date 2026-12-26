import { volumeLine, workFlagSummary, workSummary, workVolume } from '../components/works.js';
import { receiptDuplicateHint, receiptShortcuts } from '../dialogs/receipts.js';
import { heading } from '../layout/navigation.js';
import { dateFmt, esc, money, people, timeFmt } from '../lib/format.js';
import {
  ENGINEERS,
  activeEngineer,
  available,
  badge,
  canForemanEdit,
  due,
  engineerOf,
  filterProjects,
  filtered,
  foremanDraftActions,
  hasRole,
  isReceipt,
  numberSortControl,
  outstanding,
  paid,
  reportEntries,
  reported,
  requestNo,
  requestNumberSort,
  scoped,
  status,
  statuses,
  sum,
  teamClass
} from '../lib/model.js';
import { uiState } from '../state.js';

const coreMeasures = [['Отримав', paid, 'received'], ['Треба отримати', due, 'need-receive'], ['Відзвітував', reported, 'reported'], ['Треба відзвітувати', outstanding, 'need-report']];

const coreValue = (r, fn) => fn === due && r.stage !== 'approved' ? '—' : money(fn(r));

function coreSummary(r) {
  return '<div class="core-summary">' +
    coreMeasures.map(([label, fn, key]) => '<div class="core-cell ' + key + '"><span>' + label + '</span><strong>' + coreValue(r, fn) +
    '</strong></div>').join('') +
    '</div>';
}

function metrics(arr) {
  return '<div class="cards core-metrics">' +
    coreMeasures.map(([l, fn, key], i) => '<div class="stat core-stat ' + key + '"><div class="stat-label">' + l + '</div><div class="stat-value">' +
    money(sum(arr.map(fn))) +
    '</div><small>' +
    ['Усі фактичні видачі', 'Лише погоджені заявки', 'Погоджені звіти', 'Незакритий залишок'][i] +
    '</small></div>').join('') +
    '</div><div class="two-col"><section class="panel"><h2>Фінанси по об’єктах</h2><p class="sub">Отримано та залишок до звітування</p>' + uiState.projects.map(p => {
    const a = arr.filter(r => r.project === p),
      pv = sum(a.map(paid)),
      closed = pv - sum(a.map(outstanding)),
      max = Math.max(1, ...uiState.projects.map(p => sum(arr.filter(r => r.project === p).map(paid))));
    return '<div class="bar-group"><div class="bar-top"><span>' + esc(p) + '</span><b>' + money(pv) +
      '</b></div><div class="bar-track"><i style="width:' +
      closed / max * 100 +
      '%"></i><i class="pending" style="width:' +
      (pv - closed) / max * 100 +
      '%"></i></div></div>';
  }).join('') + '<div class="legend"><span>Закрито</span><span>Треба відзвітувати</span></div></section><section class="panel"><h2>Стан роботи</h2><p class="sub">Поточні завдання та контроль</p>' + [['На погодженні', arr.filter(r => r.stage === 'new').length, '▤'], ['До оплати', money(sum(arr.map(due))), '₴'], ['Звіти на перевірці', arr.reduce((s, r) => s + r.reports.filter(x => x.state === 'pending').length, 0), '◷']].map(x => '<div class="progress-line"><span class="progress-icon">' + x[2] + '</span><span>' + x[0] + '</span><b>' +
    x[1] +
    '</b></div>').join('') + '</section></div>';
}

function filters() {
  return '<div class="filters">' + (!['issued', 'reported'].includes(uiState.view) ? numberSortControl() : '') +
    '<input id="search" placeholder="Пошук за номером, назвою, виконробом" aria-label="Пошук" value="' +
    esc(uiState.query) +
    '"><select id="objectFilter" aria-label="Об’єкт"><option value="">Всі об’єкти</option>' +
    filterProjects().map(p => '<option ' + (p === uiState.projectFilter ? 'selected' : '') + '>' + esc(p) + '</option>').join('') +
    '</select><select id="statusFilter" aria-label="Статус"><option value="">Всі статуси</option>' +
    Object.entries(statuses).filter(([k]) => k !== 'cancelled').map(([k, v]) => '<option value="' + k + '" ' + (k === uiState.statusFilter ? 'selected' : '') + '>' + v + '</option>').join('') +
    '</select>' + (uiState.role !== 'foreman' ? '<select id="personFilter" aria-label="Виконроб"><option value="">Всі виконроби</option>' +
    [...new Set(scoped().map(r => r.person))].map(p => '<option ' + (p === uiState.personFilter ? 'selected' : '') + '>' + esc(p) + '</option>').join('') +
    '</select><select id="engineerFilter" aria-label="Головний інженер"><option value="">Всі інженери</option>' +
    [...ENGINEERS, 'Не призначено'].map(n => '<option ' + (uiState.engineerFilter === n ? 'selected' : '') + '>' + esc(n) + '</option>').join('') +
    '</select>' : '') +
    '</div>';
}

function approvalQueueRows(arr) {
  return '<div class="approval-queue">' +
    arr.map(r => '<article class="approval-card"><div class="approval-card-main"><div class="approval-card-meta"><span class="req-id">№' +
    esc(requestNo(r)) +
    '</span><span class="muted">' +
    dateFmt(r.created) +
    '</span>' +
    badge(r) +
    '</div><h3>' +
    esc(r.project) +
    '</h3><p class="muted">' +
    esc(r.person) + (isReceipt(r) ? '' : ' · Виконавець: ' + esc(r.executor || '—')) +
    '</p><p class="approval-work">' +
    esc(workSummary(r)) +
    ' · ' +
    esc(workVolume(r)) +
    '</p>' +
    receiptDuplicateHint(r) +
    '</div><div class="approval-decision"><span class="muted">Запитано</span><strong>' +
    money(r.amount) +
    '</strong><div class="action-list"><button class="btn primary" data-act="approve" data-id="' +
    r.id +
    '">Погодити</button><button class="btn danger" data-act="return" data-id="' +
    r.id +
    '">На доопрацювання</button><button class="btn" data-open="' +
    r.id +
    '">' + (isReceipt(r) ? 'Переглянути чеки' : 'Переглянути роботи') +
    '</button></div></div></article>').join('') +
    '</div>';
}

function requestQuickActions(r) {
  return (uiState.role === 'foreman' ? canForemanEdit(r) ? foremanDraftActions(r, true) : (uiState.role !== 'foreman' || r.own) && available(r) > 0 ? '<button class="btn primary mini" data-act="report" data-id="' + r.id + '">Подати звіт</button>' : '' : '') + (hasRole('pto') && r.stage === 'new' ? '<button class="btn primary mini" data-act="approve" data-id="' + r.id +
    '">Погодити</button><button class="btn danger mini" data-act="return" data-id="' +
    r.id +
    '">Доопрацювання</button>' : '') +
    '<button class="btn mini" data-open="' +
    r.id +
    '">Деталі</button>';
}

function tableBody(arr) {
  if (!arr.length) return '<div class="empty">Немає заявок за вибраними умовами.</div>';
  if (uiState.role === 'foreman' && uiState.requestLayout === 'cards') return layoutSwitch() + foremanList(arr);
  if (hasRole('pto') && uiState.view === 'queue') return approvalQueueRows(arr);
  return (uiState.role === 'foreman' ? layoutSwitch() : '') +
    '<div class="scroll compact-register-scroll"><table class="compact-register"><thead><tr><th>Заявка / дата</th><th>Виконроб / об’єкт</th><th>Роботи / чеки</th>' +
    coreMeasures.map(([l, f, k]) => '<th class="' + k + '">' + l + '</th>').join('') +
    '<th>Статус</th></tr></thead><tbody>' +
    arr.map(r => '<tr><td><button class="link-button" data-open="' + r.id + '">№' + esc(requestNo(r)) +
    '</button><div class="muted">' +
    dateFmt(r.created) +
    '</div><span class="small-request-sum">Заявка: ' +
    money(r.amount) +
    '</span><div class="compact-row-actions">' +
    requestQuickActions(r) +
    '</div></td><td class="compact-person"><b>' +
    esc(r.person) +
    '</b><div class="muted">' +
    esc(r.project) +
    '</div></td><td class="compact-work">' +
    esc(workSummary(r)) +
    '<div class="muted">' +
    esc(workVolume(r)) +
    '</div></td>' +
    coreMeasures.map(([l, fn, k]) => '<td class="money ' + k + '">' + coreValue(r, fn) + (fn === paid && r.payments.length ? '<div class="muted">' + dateFmt(r.payments.at(-1).date) + '</div>' : fn === reported && reported(r) > 0 ? '<div class="muted">' +
    dateFmt(isReceipt(r) ? r.review : r.reports.filter(x => x.state === 'accepted').at(-1)?.review) +
    '</div>' : '') +
    '</td>').join('') +
    '<td>' +
    badge(r) +
    '</td></tr>').join('') +
    '</tbody><tfoot><tr><td colspan="3">ВСЬОГО · ' +
    arr.length +
    ' заявок</td>' +
    coreMeasures.map(([l, fn, k]) => '<td class="' + k + '">' + money(sum(arr.map(fn))) + '</td>').join('') +
    '<td></td></tr></tfoot></table></div><div class="mobile-list">' +
    arr.map(r => '<article class="mobile-card"><div class="row"><span class="req-id">№' + esc(requestNo(r)) + ' · ' +
    dateFmt(r.created) +
    '</span>' +
    badge(r) +
    '</div><h3>' +
    esc(r.project) +
    '</h3><p class="muted">' +
    esc(r.person) +
    ' · ' +
    esc(workSummary(r)) +
    '</p>' +
    coreSummary(r) +
    '<div class="mobile-actions">' +
    requestQuickActions(r) +
    '</div></article>').join('') +
    '</div>';
}

function layoutSwitch() {
  return '<div class="action-list" style="padding:8px 0"><button class="btn mini ' + (uiState.requestLayout === 'cards' ? 'primary' : '') +
    '" data-layout="cards" aria-pressed="' + (uiState.requestLayout === 'cards') +
    '">Картки</button><button class="btn mini ' + (uiState.requestLayout === 'list' ? 'primary' : '') +
    '" data-layout="list" aria-pressed="' + (uiState.requestLayout === 'list') +
    '">Список</button></div>';
}

function foremanList(arr) {
  if (uiState.requestLayout === 'list') return tableBody(arr);
  return (uiState.view === 'dashboard' ? layoutSwitch() : '') + '<div class="foreman-list">' +
    arr.map(r => '<article class="foreman-request" data-foreman-request="' + r.id +
    '"><div class="fr-top"><span class="req-id">№' +
    esc(requestNo(r)) +
    ' · ' +
    dateFmt(r.created) +
    '</span>' +
    badge(r) +
    '</div><h3><button class="foreman-card-title" ' + ((uiState.role !== 'foreman' || r.own) && available(r) > 0 ? 'data-act="report" data-id="' + r.id + '"' : 'data-open="' + r.id + '"') +
    '>' +
    esc(workSummary(r)) +
    '</button></h3>' +
    volumeLine(r) +
    '<p>' + (uiState.training ? esc(r.person) + ' · ' : '') +
    esc(r.project) +
    '</p>' + (r.stage === 'returned' ? '<div class="foreman-return"><b>' + esc(workFlagSummary(r) || 'Що виправити:') + '</b> ' + esc(r.note) +
    '</div>' : '') +
    coreSummary(r) + (uiState.view === 'reports' && (uiState.role !== 'foreman' || r.own) && available(r) > 0 ? '<p class="muted">Доступно для звітування: <b>' + money(available(r)) + '</b></p>' : '') +
    '<div class="fr-actions">' + (canForemanEdit(r) ? foremanDraftActions(r) : (uiState.role !== 'foreman' || r.own) && available(r) > 0 ? '<button class="btn primary" data-act="report" data-id="' + r.id + '">Подати звіт</button>' : '') +
    '<button class="btn" data-open="' +
    r.id +
    '">Деталі</button></div></article>').join('') +
    '</div>';
}

function foremanHome(arr) {
  const reportable = arr.filter(r => (uiState.role !== 'foreman' || r.own) && available(r) > 0),
    revise = arr.filter(r => r.own && r.stage === 'returned');
  return '<section class="foreman-welcome"><div class="welcome-text"><p>Кабінет виконроба</p><h1>Вітаємо, ' +
    esc(people.foreman.split(' ')[0]) +
    '!</h1><p>Оберіть, що потрібно зробити.</p></div><div class="foreman-total"><small>Потрібно відзвітувати</small><strong>' +
    money(sum(arr.filter(r => uiState.role !== 'foreman' || r.own).map(outstanding))) +
    '</strong><span>За всіма вашими заявками</span></div></section><div class="foreman-shortcuts foreman-create-grid"><button class="shortcut main-shortcut" data-act="newWorks"><span class="shortcut-icon">＋</span><strong>Подати заявку</strong><small>Тільки роботи</small></button>' +
    receiptShortcuts() +
    '</div><div class="foreman-shortcuts foreman-nav-grid"><button class="shortcut" data-view="reports"><span class="shortcut-icon">✓</span><strong>Відзвітуватися по заявці</strong><small>' +
    reportable.length +
    ' заявок, доступних для звітування</small></button><button class="shortcut" data-view="registry"><span class="shortcut-icon">▤</span><strong>' + (uiState.training ? 'Спільні тестові заявки' : 'Мої заявки') +
    '</strong><small>Перевірити статус та оплату</small></button></div>' + (revise.length ? '<section class="panel foreman-attention"><h2>Потрібно виправити</h2>' + foremanList(revise) + '</section>' : '') +
    '<section class="panel foreman-recent"><div class="fr-head"><h2>Останні заявки</h2><button class="btn mini" data-view="registry">Всі заявки</button></div>' +
    foremanList(arr.filter(r => status(r) !== 'closed').sort((a, b) => b.id - a.id).slice(0, 3)) +
    '</section>';
}

function foremanReports(arr) {
  const ready = arr.filter(r => (uiState.role !== 'foreman' || r.own) && available(r) > 0).sort(requestNumberSort);
  return heading('Відзвітуватися по заявці', 'Натисніть на потрібну заявку.') +
    '<section class="panel foreman-report-panel"><div class="fr-head"><h2>Доступні заявки</h2><span class="muted">' +
    ready.length +
    '</span></div><div class="filters">' +
    numberSortControl() +
    '</div>' + (ready.length ? '<div class="report-pick-list">' +
    ready.map(r => '<button type="button" class="report-pick" data-act="report" data-id="' + r.id +
    '"><span class="report-pick-main"><span class="muted">№' +
    esc(requestNo(r)) +
    ' · ' +
    dateFmt(r.created) +
    '</span><strong>' +
    esc(r.project) +
    '</strong><span>' +
    esc(workSummary(r)) +
    '</span></span><span class="report-pick-amount"><small>Можна відзвітувати</small><b>' +
    money(available(r)) +
    '</b><span class="report-pick-action">Подати звіт</span></span></button>').join('') +
    '</div>' : '<div class="empty">Немає заявок, доступних для звітування.</div>') +
    '</section>';
}

function viewRequests() {
  let a = scoped();
  if (uiState.view === 'closed') a = a.filter(r => status(r) === 'closed');
  else if (uiState.view === 'registry' || uiState.view === 'dashboard') a = a.filter(r => status(r) !== 'closed');
  if (uiState.view === 'queue') a = a.filter(r => r.stage === 'new');
  if (uiState.view === 'payments') a = a.filter(r => r.stage === 'approved' && due(r) > 0);
  if (uiState.view === 'reports') a = a.filter(r => paid(r) > 0);
  return [...a].sort(requestNumberSort);
}

function groupedRows(arr) {
  if (uiState.role === 'foreman') return tableBody(arr);
  const groups = [...ENGINEERS, 'Не призначено'].map(e => [e, arr.filter(r => engineerOf(r) === e).sort(requestNumberSort)]).filter(([e, a]) => a.length || ENGINEERS.includes(e) && (!uiState.engineerFilter || uiState.engineerFilter === e) && (!activeEngineer() || e === activeEngineer()));
  return groups.map(([e, a]) => '<section class="engineer-block ' + teamClass(e) +
    '"><div class="engineer-heading"><h3>Головний інженер: ' +
    esc(e) +
    '</h3><span>' +
    a.length +
    ' заявок' + (uiState.view === 'queue' ? '' : ' · Треба отримати ' + money(sum(a.map(due)))) +
    '</span></div>' +
    tableBody(a) +
    '</section>').join('') || '<div class="empty">Немає заявок.</div>';
}

function registry(title) {
  const a = filtered(viewRequests());
  return (uiState.view === 'payments' ? '<section class="panel payment-summary"><h2>Підсумки по виконробах</h2><p class="sub">До видачі за погодженими заявками</p><div class="pay-summary-grid">' +
    [...new Set(a.map(r => r.person))].map(p => '<div class="pay-sum"><span>' + esc(p) + '</span><b>' + money(sum(a.filter(r => r.person === p).map(due))) +
    '</b></div>').join('') +
    '<div class="pay-sum total"><span>Всього</span><b>' +
    money(sum(a.map(due))) +
    '</b></div></div></section>' : '') +
    '<section class="panel table-panel"><div class="table-top"><div><h2>' +
    title +
    '</h2><p class="sub" id="rowCount">' +
    a.length +
    ' заявок</p></div>' + (uiState.role === 'foreman' ? '' : '<button class="btn mini" data-act="export">Експорт CSV</button>') +
    '</div>' +
    filters() +
    '<div id="rows">' +
    groupedRows(a) +
    '</div></section>';
}

function ledger(type, arr) {
  let rows = arr.flatMap(r => (type === 'issued' ? r.payments : reportEntries(r).filter(x => x.state === 'accepted')).map(x => ({
    r,
    x
  }))).sort((a, b) => b.x.date.localeCompare(a.x.date));
  return heading(type === 'issued' ? 'Видано коштів' : 'Відзвітовано коштів', type === 'issued' ? 'Окремі фактичні видачі коштів за заявками' : 'Погоджені ВТВ звіти, включно з відшкодуваннями чеків до оплати') +
    '<section class="panel table-panel"><div class="table-top"><div><h2>' + (type === 'issued' ? 'Журнал видач' : 'Журнал звітів') +
    '</h2><p class="sub" id="rowCount">' +
    rows.length +
    ' операцій</p></div><button class="btn mini" data-act="exportLedger">Експорт CSV</button></div>' +
    filters() +
    '<div id="rows">' +
    ledgerBody(type, rows) +
    '</div></section>';
}

function ledgerRows(type) {
  return filtered(scoped()).flatMap(r => (type === 'issued' ? r.payments : reportEntries(r).filter(x => x.state === 'accepted')).map(x => ({
    r,
    x
  }))).sort((a, b) => b.x.date.localeCompare(a.x.date));
}

function ledgerBody(type, rows) {
  if (!rows.length) return '<div class="empty">Немає операцій.</div>';
  return '<div class="ledger-scroll"><table><thead><tr><th>Дата</th><th>№ заявки</th><th>Виконроб</th><th>Назва об’єкта</th><th>' + (type === 'issued' ? 'Сума видана' : 'Сума') +
    '</th><th>' + (type === 'issued' ? 'Примітка' : 'Кому / за що') +
    '</th><th>' + (type === 'issued' ? 'Залишок до видачі' : 'Залишок до закриття') +
    ' (поточний)</th>' + (type === 'reported' ? '<th>Примітка ВТВ</th><th>Дата погодження</th>' : '') +
    '<th>Дія</th></tr></thead><tbody>' + rows.map(({
    r,
    x
  }) => '<tr><td>' + dateFmt(x.date) + '</td><td class="req-id">№' + esc(requestNo(r)) + '</td><td>' + esc(r.person) +
    '</td><td>' +
    esc(r.project) +
    '</td><td class="money">' +
    money(x.amount) +
    '</td><td class="desc-cell">' +
    esc(x.note || '—') +
    '</td><td>' +
    money(type === 'issued' ? due(r) : outstanding(r)) +
    '</td>' + (type === 'reported' ? '<td>' + esc(x.comment || '—') + '</td><td>' + dateFmt(x.review) + '</td>' : '') +
    '<td><button class="btn mini" data-open="' +
    r.id +
    '">Деталі</button></td></tr>').join('') + '</tbody><tfoot><tr><td colspan="4">ВСЬОГО</td><td>' + money(sum(rows.map(({
    x
  }) => x.amount))) + '</td><td colspan="' + (type === 'issued' ? 3 : 5) + '"></td></tr></tfoot></table></div>';
}

function operationHistory(arr) {
  const entries = arr.flatMap(r => r.history.map(h => ({
    ...h,
    id: requestNo(r),
    title: r.title,
    project: r.project
  }))).sort((a, b) => b.date.localeCompare(a.date));
  return '<section class="panel table-panel"><div class="table-top"><div><h2>Журнал дій</h2><p class="sub">Хто, коли і яку операцію виконав</p></div></div><div class="history-list">' +
    entries.map(h => '<div class="history-item"><span class="progress-icon">◷</span><div><b>' + esc(h.action) + '</b><p>№' + h.id +
    ' · ' +
    esc(h.title) +
    ' · ' +
    esc(h.actor) +
    ' (' +
    esc(h.role) +
    ')</p></div><time>' +
    timeFmt(h.date) +
    '</time></div>').join('') +
    '</div></section>';
}

function help() {
  return '<section class="panel"><h2>Порядок роботи</h2><ol style="line-height:1.9"><li>Виконроб подає заявку на роботи або відшкодування чеків (сума та фото кожного чека).</li><li>ВТВ погоджує суму або повертає заявку.</li><li>Бухгалтерія записує фактичні оплати. Виконроб може подати звіт за погодженою заявкою ще до оплати.</li><li>ВТВ погоджує звіт. Бухгалтерія проводить погоджені чеки та звіти в обліковій програмі і підтверджує проведення в окремій вкладці.</li></ol><div class="notice">Кожен користувач входить своїм обліковим записом ChatGPT. Доступ до сайту надається за приватним запрошенням власника, а роль та команда призначаються у профілі працівника. Сама система не здійснює банківських платежів, а обліковує їх.</div></section>';
}

export {
  coreSummary,
  filters,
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
};
