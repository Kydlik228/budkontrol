import { perform } from '../api/actions.js';
import { attachForm, field, form, openModal } from '../components/forms.js';
import { fileUrl, receiptDetails } from '../dialogs/receipts.js';
import { heading } from '../layout/navigation.js';
import { $, dateFmt, esc, money, timeFmt } from '../lib/format.js';
import {
  ENGINEERS,
  engineerOf,
  hasRole,
  isReceipt,
  postingEntries,
  receiptLabel,
  requestNo,
  requestNumberSort,
  requestPayload,
  sum,
  teamClass
} from '../lib/model.js';
import { uiState } from '../state.js';
import { filters } from './registry.js';

function postingCard(r, p, review = false) {
  const isCheck = r.kind === 'receipt',
    id = isCheck ? 'receipt' : p.id,
    amt = isCheck ? r.approved : p.amount,
    docCount = isCheck ? (r.receipts || []).length : (p.attachments || []).length,
    docLabel = p.summaryOnly ? 'Зведена сума (без дати)' : isCheck ? 'Чеки: ' + docCount : 'Документи: ' + docCount;
  const status = review ? '<span class="badge report">На перевірці</span>' : p.posting ? '<span class="posting-status posted">Проведено в обліковій програмі</span>' : '<span class="posting-status waiting">Очікує проведення</span>';
  return '<article class="posting-card"><div class="posting-main"><div class="posting-line"><button class="link-button" data-open="' +
    r.id +
    '">№' +
    esc(requestNo(r)) +
    '</button>' +
    status +
    '</div><h3>' +
    esc(r.project) +
    '</h3><p>' +
    esc(r.person) +
    ' · ' +
    esc(engineerOf(r)) +
    ' · ' + (isCheck ? esc(receiptLabel(r)) : 'Звіт за роботи') +
    '</p><p class="muted">' +
    dateFmt(isCheck ? r.review : p.review || p.date) +
    ' · ' +
    docLabel + (p.posting ? ' · ' + esc(p.posting.actor) + ' ' + timeFmt(p.posting.date) : '') +
    '</p>' + (p.posting?.reference ? '<p class="muted">Документ в обліковій програмі: ' + esc(p.posting.reference) + '</p>' : '') +
    '</div><div class="posting-side"><strong>' +
    money(amt) +
    '</strong><div class="posting-actions"><button class="btn mini" data-act="postingDetail" data-id="' +
    r.id +
    '" data-report="' +
    esc(id) +
    '">' + (isCheck ? 'Переглянути чеки' : 'Деталі звіту') +
    '</button>' + (review && hasRole('pto') ? '<button class="btn primary mini" data-act="acceptReport" data-id="' + r.id + '" data-report="' + esc(id) +
    '">Погодити</button><button class="btn danger mini" data-act="rejectReport" data-id="' +
    r.id +
    '" data-report="' +
    esc(id) +
    '">Повернути</button>' : !review && hasRole('accountant') && !p.posting ? '<button class="btn primary mini" data-act="post1c" data-id="' + r.id + '" data-report="' + esc(id) +
    '">Проведено в обліковій програмі</button>' : '') +
    '</div></div></article>';
}

function correctionPanel(arr) {
  const cs = arr.flatMap(r => (r.corrections || []).map(c => ({
    r,
    c
  }))).sort((a, b) => b.c.date.localeCompare(a.c.date));
  if (!cs.length) return '';
  return '<section class="panel"><div class="table-top"><h2>Коригування в обліковій програмі</h2><b>' +
    cs.filter(x => !x.c.posting).length +
    ' до проведення</b></div>' + cs.map(({
    r,
    c
  }) => '<div class="entry"><div class="row"><b>' + esc(c.kind) + ' · №' + esc(requestNo(r)) +
    '</b><span class="posting-status ' + (c.posting ? 'posted' : 'waiting') +
    '">' + (c.posting ? 'Проведено' : 'Потрібно коригувати') +
    '</span></div><p>' +
    esc(c.detail) +
    '</p><p class="muted">' +
    esc(c.reason) +
    ' · ' +
    esc(c.actor) +
    ' · ' +
    dateFmt(c.date) +
    '</p>' + (hasRole('accountant') && !c.posting ? '<button class="btn primary mini" data-act="correct1c" data-id="' + r.id + '" data-report="' + esc(c.id) +
    '">Підтвердити коригування в обліковій програмі</button>' : '') +
    '</div>').join('') + '</section>';
}

function postingPage(arr) {
  const all = arr.flatMap(r => postingEntries(r).map(p => ({
      r,
      p
    }))),
    pending = all.filter(x => !x.p.posting),
    done = all.filter(x => x.p.posting);
  const selected = uiState.postingMode === 'done' ? done : uiState.postingMode === 'all' ? all : pending;
  return heading('Звіти · Облікова програма', 'Погоджені ВТВ звіти та чеки. Бухгалтер проводить їх в обліковій програмі і підтверджує тут.') +
    correctionPanel(arr) +
    '<section class="panel posting-panel"><div class="posting-toolbar"><button class="btn ' + (uiState.postingMode === 'pending' ? 'primary' : '') +
    '" data-posting-mode="pending" id="postPending">До проведення (' +
    pending.length +
    ')</button><button class="btn ' + (uiState.postingMode === 'done' ? 'primary' : '') +
    '" data-posting-mode="done" id="postDone">Проведено (' +
    done.length +
    ')</button><button class="btn ' + (uiState.postingMode === 'all' ? 'primary' : '') +
    '" data-posting-mode="all" id="postAll">Усі (' +
    all.length +
    ')</button><strong id="postTotal">' +
    money(sum(selected.map(x => x.r.kind === 'receipt' ? x.r.approved : x.p.amount))) +
    '</strong></div>' +
    filters() +
    '<div id="rows">' +
    postingGroups(selected) +
    '</div></section>';
}

function refreshPostingRows(arr) {
  const all = arr.flatMap(r => postingEntries(r).map(p => ({
      r,
      p
    }))),
    pending = all.filter(x => !x.p.posting),
    done = all.filter(x => x.p.posting),
    selected = uiState.postingMode === 'done' ? done : uiState.postingMode === 'all' ? all : pending;
  $('#postPending').textContent = 'До проведення (' + pending.length + ')';
  $('#postDone').textContent = 'Проведено (' + done.length + ')';
  $('#postAll').textContent = 'Усі (' + all.length + ')';
  $('#postTotal').textContent = money(sum(selected.map(x => isReceipt(x.r) ? x.r.approved : x.p.amount)));
  $('#rows').innerHTML = postingGroups(selected);
}

function postingGroups(items, review = false) {
  if (!items.length) return '<div class="empty">' + (review ? 'Немає звітів на погодженні.' : 'Немає записів за вибраними умовами.') +
    '</div>';
  return [...ENGINEERS, 'Не призначено'].map(e => {
    const group = items.filter(x => engineerOf(x.r) === e).sort((a, b) => requestNumberSort(a.r, b.r));
    return group.length ? '<section class="posting-group ' + teamClass(e) + '"><div class="engineer-heading"><h3>' + esc(e) +
      '</h3><b>' +
      money(sum(group.map(x => x.r.kind === 'receipt' ? x.r.approved : x.p.amount))) +
      '</b></div>' + group.map(({
      r,
      p
    }) => postingCard(r, p, review)).join('') + '</section>' : '';
  }).join('');
}

function ptoReportsPage(arr) {
  const items = arr.flatMap(r => r.reports.filter(p => p.state === 'pending').map(p => ({
    r,
    p
  })));
  return heading('Погодження звітів', 'Перегляньте суму та документи, погодьте або поверніть виконробу.') +
    '<section class="panel posting-panel">' +
    filters() +
    '<div id="rows">' +
    postingGroups(items, true) +
    '</div></section>';
}

function postingDetail(r, id) {
  const isCheck = r.kind === 'receipt',
    p = isCheck ? r : r.reports.find(x => x.id === id);
  if (!p) return;
  const docs = isCheck ? receiptDetails(r, true) : '<section class="receipt-detail"><h3>Документи звіту</h3>' + ((p.attachments || []).length ? p.attachments.map(x => '<a class="btn" href="' + fileUrl(r, x) + '">' + esc(x.name) + '</a>').join(' ') : '<p class="muted">Немає прикріплених документів.</p>') + (p.note ? '<p>' + esc(p.note) + '</p>' : '') +
    '</section>';
  openModal(isCheck ? receiptLabel(r) + ' · №' + esc(requestNo(r)) : 'Звіт за заявкою №' + esc(requestNo(r)), '<div class="compact-op"><b>' + esc(r.project) + '</b> · ' + esc(r.person) +
    '<p class="compact-post-amount">' +
    money(isCheck ? r.amount : p.amount) +
    '</p></div><div class="action-list posting-modal-actions">' + (hasRole('accountant') && !p.posting && (isCheck ? r.stage === 'approved' : p.state === 'accepted') ? '<button class="btn primary" data-act="post1c" data-id="' + r.id + '" data-report="' + esc(id) +
    '">Проведено в обліковій програмі</button>' : hasRole('pto') && !isCheck && p.state === 'pending' ? '<button class="btn primary" data-act="acceptReport" data-id="' + r.id + '" data-report="' + esc(id) +
    '">Погодити звіт</button><button class="btn danger" data-act="rejectReport" data-id="' +
    r.id +
    '" data-report="' +
    esc(id) +
    '">Повернути</button>' : '') + (p.posting ? '<span class="posting-status posted">Проведено в обліковій програмі · ' + esc(p.posting.actor) + '</span>' : '') +
    '</div>' +
    docs, true);
}

function confirmPosting(r, id) {
  if (!hasRole('accountant')) return;
  const p = r.kind === 'receipt' && id === 'receipt' ? r : r.reports.find(x => x.id === id);
  if (!p || p.posting || (r.kind === 'receipt' ? r.stage !== 'approved' : p.state !== 'accepted')) return;
  openModal('Підтвердити проведення в обліковій програмі', form('<div class="compact-op"><b>№' + esc(requestNo(r)) + ' · ' + esc(r.project) + '</b><p>' + esc(r.person) +
    ' · ' +
    money(r.kind === 'receipt' ? r.approved : p.amount) +
    '</p></div><p>Підтверджуйте лише після фактичного проведення в обліковій програмі.</p>' +
    field('Номер документа в обліковій програмі *', 'reference', 'text', '', 'required maxlength="120" pattern=".*\\S.*" placeholder="Якщо номера немає, введіть «нема»" title="Введіть номер документа в обліковій програмі або «нема»"'), 'Підтвердити проведення'));
  attachForm(f => perform('/api/operation', requestPayload('post1c', r, {
    reportId: id,
    reference: f.get('reference').trim()
  }), null, 'Проведення в обліковій програмі підтверджено.'));
}

export { confirmPosting, postingDetail, postingGroups, postingPage, ptoReportsPage, refreshPostingRows };
