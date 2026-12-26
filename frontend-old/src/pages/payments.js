import { perform } from '../api/actions.js';
import { notify } from '../components/notify.js';
import { workSummary } from '../components/works.js';
import { heading } from '../layout/navigation.js';
import { render } from '../layout/render.js';
import { $, dateFmt, esc, money, round, today } from '../lib/format.js';
import {
  ENGINEERS,
  due,
  engineerOf,
  filtered,
  hasRole,
  paid,
  postingBadge,
  requestNo,
  requestPayload,
  sum,
  teamClass,
  teamSort
} from '../lib/model.js';
import { uiState } from '../state.js';
import { filters, viewRequests } from './registry.js';

const fullPayments = new Set();

function fullCheck(id, checked = false) {
  return '<label class="full-check"><input type="checkbox" name="payFull" data-full="' + id + '" ' + (checked ? 'checked' : '') +
    '> Сплатити всю суму</label>';
}

const payableGroups = arr => [...ENGINEERS, 'Не призначено'].filter(e => !uiState.engineerFilter || uiState.engineerFilter === e).map(e => ({
  engineer: e,
  items: arr.filter(r => engineerOf(r) === e).sort(teamSort)
})).filter(g => g.items.length || ENGINEERS.includes(g.engineer));

function paymentOverview(arr) {
  return payableGroups(arr).map(({
    engineer: e,
    items: a
  }) => '<section class="pay-overview-card ' + teamClass(e) +
    '"><div class="pay-overview-title"><div><span>Всього по ' +
    esc(e) +
    '</span><small>Треба отримати</small></div><strong>' +
    money(sum(a.map(due))) +
    '</strong></div>' + ([...new Set([...(uiState.projectFilter || uiState.query || uiState.statusFilter ? [] : uiState.directory.filter(x => x.engineer === e && (!uiState.personFilter || uiState.personFilter === x.name)).map(x => x.name)), ...a.map(r => r.person)])].map(n => '<div class="pay-overview-person"><span>' + esc(n) + '</span><b>' +
    money(sum(a.filter(r => r.person === n).map(due))) +
    '</b></div>').join('') || '<p class="muted">Немає сум до видачі</p>') +
    '</section>').join('');
}

function paymentRows(arr) {
  return payableGroups(arr).map(({
    engineer: e,
    items: a
  }) => '<section class="pay-engineer ' + teamClass(e) +
    '"><div class="engineer-heading"><h2>Головний інженер: ' +
    esc(e) +
    '</h2><div class="pay-total-heading"><small>Всього по ' +
    esc(e) +
    ' · до видачі</small><strong>' +
    money(sum(a.map(due))) +
    '</strong></div></div>' + (a.length ? [...new Set(a.map(r => r.person))].map(n => {
    const b = a.filter(r => r.person === n);
    return '<div class="pay-person"><h3>' + esc(n) + ' <small>Всього до видачі: <b>' + money(sum(b.map(due))) +
      '</b></small></h3><div class="payment-scroll"><table class="payment-table payment-table-simple"><thead><tr><th>№ заявки</th><th>Об’єкт / роботи</th><th>Сума заявки</th><th>Отримав</th><th>Треба отримати</th><th>Видано зараз, грн</th><th>Дія</th></tr></thead><tbody>' +
      b.map(r => '<tr><td><button class="link-button" data-open="' + r.id + '">№' + esc(requestNo(r)) +
      '</button><div class="muted">' +
      dateFmt(r.created) +
      '</div></td><td class="desc-cell"><b>' +
      esc(r.project) +
      '</b><div class="muted">' +
      esc(workSummary(r)) +
      '</div>' +
      postingBadge(r) +
      '</td><td class="request-amount money"><b>' +
      money(r.amount) +
      '</b>' + (r.approved !== r.amount ? '<div class="approval-amount">Погоджено: ' + money(r.approved) + '</div>' : '') +
      '</td><td class="received">' +
      money(paid(r)) +
      '</td><td class="need-receive money">' +
      money(due(r)) +
      '</td><td class="payment-input-cell">' +
      fullCheck(r.id, fullPayments.has(r.id)) +
      '<input ' + (fullPayments.has(r.id) ? 'hidden disabled ' : '') +
      'class="inline-pay"  data-pay="' +
      r.id +
      '" id="pay-' +
      r.id +
      '" aria-label="Видано за заявкою ' +
      r.id +
      '" type="number" min="0.01" step="0.01" max="' +
      due(r) +
      '" value="' +
      esc(uiState.paymentDrafts[r.id] || '') +
      '" placeholder="0,00"></td><td><button class="btn primary mini" data-act="inlinePay" data-id="' +
      r.id +
      '">Записати</button></td></tr>').join('') +
      '</tbody><tfoot><tr><td colspan="2">Всього по ' +
      esc(n) +
      '</td><td class="request-amount money">' +
      money(sum(b.map(r => r.amount))) +
      '</td><td class="received">' +
      money(sum(b.map(paid))) +
      '</td><td class="need-receive">' +
      money(sum(b.map(due))) +
      '</td><td colspan="2"></td></tr></tfoot></table></div></div>';
  }).join('') : '<div class="empty">Немає погоджених неоплачених заявок.</div>') + '<div class="engineer-total"><span>Всього по ' + esc(e) + ' · треба отримати <small class="engineer-request-total">Сума заявок: ' + money(sum(a.map(r => r.amount))) + '</small></span><strong>' + money(sum(a.map(due))) + '</strong></div></section>').join('');
}

function paymentPage() {
  const arr = filtered(viewRequests());
  return heading('Список оплат', 'Головний інженер → виконроб → заявки за номером. Введіть суму або виберіть весь залишок і натисніть «Записати».') +
    '<section class="panel pay-toolbar"><div><span class="muted">Всього до видачі</span><h2 id="paymentTotal">' +
    money(sum(arr.map(due))) +
    '</h2></div><label>Дата видачі <input id="paymentDate" type="date" max="' +
    today() +
    '" value="' +
    esc(uiState.paymentDate) +
    '"></label></section><section class="panel pay-summary-panel"><h2>Підсумки поточного списку</h2><p class="sub">Треба отримати за погодженими заявками; суми зменшуються після видачі.</p><div id="payOverview" class="pay-overview-grid">' +
    paymentOverview(arr) +
    '</div></section><section class="panel table-panel"><div class="table-top"><h2>Черга на видачу</h2><p id="rowCount" class="sub">' +
    arr.length +
    ' заявок</p></div>' +
    filters() +
    '<div id="rows">' +
    paymentRows(arr) +
    '</div></section>';
}

async function saveInlinePayment(r) {
  if (!hasRole('accountant') || !r || r.stage !== 'approved' || due(r) <= 0) return;
  const a = fullPayments.has(r.id) ? due(r) : round(Number($('#pay-' + r.id)?.value));
  if (!Number.isFinite(a) || a <= 0 || a > due(r)) {
    notify('Вкажіть суму від 0,01 до ' + money(due(r)));
    return;
  }
  const result = await perform('/api/operation', requestPayload('pay', r, {
    amount: a,
    date: uiState.paymentDate,
    method: 'Не вказано',
    note: 'Видача за списком бухгалтерії'
  }), null, 'Записано видачу за заявкою №' + esc(requestNo(r)));
  if (result) {
    fullPayments.delete(r.id);
    delete uiState.paymentDrafts[r.id];
    render();
    $('.inline-pay:not([hidden])')?.focus?.();
  }
}

export { fullCheck, fullPayments, paymentOverview, paymentPage, paymentRows, saveInlinePayment };
