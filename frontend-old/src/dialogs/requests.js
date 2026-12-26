import { perform } from '../api/actions.js';
import {
  attachForm,
  field,
  filesField,
  form,
  openModal,
  selectField,
  textField
} from '../components/forms.js';
import { notify } from '../components/notify.js';
import {
  bindWorks,
  readWorks,
  workDetails,
  workEditor,
  workFlagSummary,
  workSummary
} from '../components/works.js';
import { $, dateFmt, esc, money, now, people, timeFmt, today } from '../lib/format.js';
import {
  available,
  badge,
  canForemanEdit,
  due,
  engineerOf,
  hasRole,
  isReceipt,
  paid,
  projectChoices,
  refundable,
  reportEntries,
  reported,
  requestNo,
  requestPayload,
  worksOf
} from '../lib/model.js';
import { coreSummary } from '../pages/registry.js';
import { uiState } from '../state.js';
import { photoLink, receiptDetails, receiptForm } from './receipts.js';

function workPhotos(r, edit = false) {
  const photos = (r?.attachments || []).filter(f => f.imageType);
  if (!photos.length) return '';
  return '<section class="receipt-detail"><h3>Фото заявки</h3><div class="receipt-photo-grid">' +
    photos.map(f => '<div>' + photoLink(r, f, f.name) + (edit ? '<label class="btn mini danger"><input type="checkbox" style="width:auto" name="removePhoto" value="' +
    esc(f.key) +
    '"> Видалити фото</label>' : '') +
    '</div>').join('') +
    '</div>' + (edit ? '<small>Позначені фото буде вилучено після збереження.</small>' : '') +
    '</section>';
}

function requestForm(r) {
  if (isReceipt(r)) return receiptForm(r);
  if (uiState.role !== 'foreman' || r && !canForemanEdit(r)) return;
  if (!projectChoices(r).length) {
    notify('ВТВ або головний інженер має спочатку закріпити об’єкт за вашою командою.');
    return;
  }
  const id = r?.id || 'після подання',
    clientId = crypto.randomUUID();
  openModal(r ? (r.stage === 'returned' ? 'Доопрацювання заявки №' : 'Редагування заявки №') + id : 'Нова заявка на роботи', form('<div class="auto-fields">' + [['№ заявки', r ? '№' + id : 'Присвоюється сервером'], ['ПІБ виконроба', people.foreman], ['Дата подання', dateFmt(r?.created || now())], ['Головний інженер', uiState.currentUser?.engineer || engineerOf({
    person: people.foreman
  })]].map(([l, v]) => '<div><span>' + l + '</span><b>' + esc(v) + '</b></div>').join('') + '</div>' + selectField('Об’єкт', 'project', projectChoices(r), r?.project) + field('Виконавець', 'executor', 'text', r?.executor || '', 'required maxlength="100" placeholder="ПІБ або назва бригади"') + (r?.note ? '<div class="foreman-return"><b>' + esc(workFlagSummary(r) || 'Коментар ВТВ') + '</b><p>' + esc(r.note) +
    '</p></div>' : '') + workPhotos(r, true) + workEditor(r) + '<details class="optional-details"' + (r ? ' open' : '') + '><summary>Додаткова інформація (необов’язково)</summary>' + field('Необхідна дата оплати', 'due', 'date', r?.due || today(), 'required') + textField('Додатковий коментар', 'description', r?.description || '') + filesField() + '</details>', r ? r.stage === 'returned' ? 'Подати повторно' : 'Зберегти зміни' : 'Подати заявку'), true);
  bindWorks();
  attachForm(async f => {
    const workItems = readWorks(f),
      executor = String(f.get('executor') || '').trim();
    if (!executor) throw Error('Вкажіть виконавця.');
    await perform('/api/operation', requestPayload(r ? 'edit' : 'new', r, {
      clientId,
      project: f.get('project'),
      executor,
      workItems,
      removePhotos: f.getAll('removePhoto'),
      description: f.get('description'),
      due: f.get('due')
    }), f, 'Заявку передано на погодження ВТВ.', true);
  });
}

function detail(r) {
  const isOwn = uiState.role === 'foreman' && r.own,
    actions = [];
  if (isOwn) {
    if (canForemanEdit(r)) actions.push(['edit', r.stage === 'returned' ? 'Виправити заявку' : 'Редагувати заявку', 'primary'], ['cancelRequest', 'Видалити заявку', 'danger']);
    if ((uiState.role !== 'foreman' || r.own) && available(r) > 0) actions.push(['report', 'Подати звіт', 'primary']);
  }
  if (hasRole('pto')) actions.push(['ptoEdit', 'Редагувати заявку', ''], ['cancelRequest', 'Видалити заявку', 'danger']);
  if (hasRole('pto') && r.stage === 'new') actions.push(['approve', 'Погодити', 'primary'], ['return', 'На доопрацювання', 'danger']);
  if (hasRole('accountant') && r.stage === 'approved' && due(r) > 0) actions.push(['pay', 'Зафіксувати оплату', 'primary']);
  if (hasRole('accountant') && refundable(r) > 0) actions.push(['refund', 'Повернення залишку', '']);
  if (hasRole('accountant') && isReceipt(r) && r.stage === 'approved' && !r.posting) actions.push(['post1c', 'Проведено в обліковій програмі', 'primary']);
  const buttons = actions.length ? '<div class="compact-detail-actions">' +
    actions.map(x => '<button class="btn ' + x[2] + '" data-act="' + x[0] + '" data-id="' + r.id + '"' + (x[0] === 'post1c' ? ' data-report="receipt"' : '') +
    '>' +
    x[1] +
    '</button>').join('') +
    '</div>' : '';
  const records = (arr, formatter) => arr.length ? arr.map(formatter).join('') : '<p class="muted">Немає операцій.</p>';
  const documentLinks = arr => (arr || []).map(f => '<a class="link-button" href="/api/file?id=' + r.id + '&amp;key=' + encodeURIComponent(f.key) + '">' +
    esc(f.name) +
    '</a>').join(' · ');
  const reportRecord = p => '<div class="entry"><div class="row"><b>' + money(p.amount) + '</b><span class="badge ' + (p.state === 'accepted' ? 'closed' : p.state === 'rejected' ? 'returned' : 'report') +
    '">' + {
    accepted: 'Погоджено',
    rejected: 'На доопрацюванні',
    pending: 'На перевірці',
    moved: 'Перенесено'
  }[p.state] + '</span>' + (p.state === 'accepted' ? '<span class="posting-status ' + (p.posting ? 'posted' : 'waiting') + '">' + (p.posting ? 'Облік: проведено' : 'Облік: очікує') +
    '</span>' : '') + '</div><p>' + esc(p.note || '—') + '</p><p class="muted">Подано ' + dateFmt(p.date) + (p.review ? ' · Рішення ' + dateFmt(p.review) : '') + '</p>' + (p.files.length ? '<p class="muted">Документи: ' + (documentLinks(p.attachments) || p.files.map(esc).join(', ')) + '</p>' : '') + (p.comment ? '<p>' + esc(p.comment) + '</p>' : '') + (hasRole('pto') && p.state === 'pending' ? '<div class="action-list"><button class="btn primary mini" data-act="acceptReport" data-id="' + r.id +
    '" data-report="' +
    p.id +
    '">Погодити звіт</button><button class="btn mini danger" data-act="rejectReport" data-id="' +
    r.id +
    '" data-report="' +
    p.id +
    '">Доопрацювання</button></div>' : '') + (hasRole('accountant') && !isReceipt(r) && p.state === 'accepted' && !p.posting ? '<button class="btn primary mini" data-act="post1c" data-id="' + r.id + '" data-report="' + esc(p.id) +
    '">Проведено в обліковій програмі</button>' : '') + (hasRole('pto') && !isReceipt(r) && p.state !== 'moved' ? '<div class="action-list"><button class="btn mini" data-act="editReport" data-id="' + r.id +
    '" data-report="' +
    esc(p.id) +
    '">Редагувати розписку</button>' + (['accepted', 'pending'].includes(p.state) ? '<button class="btn mini primary" data-act="transferReport" data-id="' + r.id + '" data-report="' +
    esc(p.id) +
    '">Перенести розписку</button>' : '') +
    '</div>' : '') + '</div>';
  const review = hasRole('pto') ? r.reports.filter(p => p.state === 'pending') : [];
  const reportHistory = reportEntries(r).filter(p => !review.includes(p));
  openModal('Заявка №' + esc(requestNo(r)), '<div class="compact-detail-intro"><div><h3>' + esc(r.project) + '</h3><p class="muted">' + esc(r.person) +
    ' · ' +
    esc(engineerOf(r)) +
    ' · ' +
    dateFmt(r.created) +
    '</p><p class="muted">' +
    esc(workSummary(r)) + (isReceipt(r) ? '' : ' · Виконавець: ' + esc(r.executor || '—')) +
    '</p></div>' +
    badge(r) +
    '</div>' +
    '<div class="compact-request-amount"><span>Сума заявки <b>' +
    money(r.amount) +
    '</b></span>' + (r.stage === 'approved' ? '<span>Погоджено <b>' + money(r.approved) + '</b></span>' : '') +
    '</div>' +
    buttons +
    coreSummary(r) + (r.legacy ? '<div class="notice"><b>Історія Excel</b> · Початковий № ' + esc(r.legacy.sourceNumber) + (r.legacy.missingRequired ? ' · У джерелі бракує даних; потрібна звірка.' : '') + (r.legacy.reportDifference ? ' · Звіт за реєстром: ' + money(r.legacy.sourceReported) + '; детальний журнал: ' +
    money(r.legacy.sourceReportDetailTotal) +
    '. Відмінність збережено.' : '') +
    '</div>' : '') + (r.note ? '<div class="notice' + (workFlagSummary(r) ? ' work-flag-notice' : '') + '">' + (workFlagSummary(r) ? '<b>' + esc(workFlagSummary(r)) + '</b><p>' : '') +
    esc(r.note) + (workFlagSummary(r) ? '</p>' : '') +
    '</div>' : '') + (!isReceipt(r) ? workPhotos(r) : '') + (review.length ? '<section class="pending-review"><h3>Звіти на погодженні</h3>' + review.map(reportRecord).join('') +
    '</section>' : '') + (isReceipt(r) ? receiptDetails(r, true) : '<details class="compact-fold"' + (workFlagSummary(r) ? ' open' : '') + '><summary>Перелік робіт <span>' +
    worksOf(r).length +
    ' поз.</span></summary>' +
    workDetails(r) +
    '</details>') +
    '<details class="compact-fold"><summary>Видачі коштів <span>' +
    r.payments.length +
    '</span></summary>' +
    records(r.payments, p => '<div class="entry"><div class="row"><span>' + dateFmt(p.date) + '</span><b>' + money(p.amount) +
    '</b></div><p class="muted">' +
    esc(p.note || '') +
    '</p></div>') +
    '</details>' +
    '<details class="compact-fold"' + (hasRole('pto') && reportHistory.length ? ' open' : '') +
    '><summary>Звіти / розписки <span>' +
    reportHistory.length +
    '</span></summary>' +
    records(reportHistory, reportRecord) +
    '</details>' +
    '<details class="compact-fold"><summary>Додаткова інформація</summary><p class="muted">Потрібна оплата до ' +
    dateFmt(r.due) +
    '</p>' + (r.description ? '<p>' + esc(r.description) + '</p>' : '') + (r.files.length ? '<p>Документи: ' + (documentLinks(r.attachments) || r.files.map(esc).join(', ')) + '</p>' : '') +
    '</details>' +
    '<details class="compact-fold"><summary>Історія операцій <span>' +
    r.history.length +
    '</span></summary>' +
    r.history.slice().reverse().map(h => '<div class="entry"><b>' + esc(h.action) + '</b><p class="muted">' + esc(h.actor) + ' · ' + timeFmt(h.date) +
    '</p></div>').join('') +
    '</details>');
}

function cancelRequestForm(r) {
  if (!hasRole('pto') && !canForemanEdit(r)) return;
  const warning = r.stage === 'approved' ? '<div class="notice"><b>Заявку вже погоджено.</b> Видачі: ' + money(paid(r)) + '. Звіти: ' +
    money(reported(r)) +
    '. Заявка зникне з робочих підсумків. Видалення не скасовує платежів чи проведень в обліковій програмі.</div>' : '';
  openModal('Видалити заявку №' + esc(requestNo(r)), form('<div class="notice"><b>' + esc(r.project) + '</b><p>' + esc(workSummary(r)) + ' · ' + money(r.amount) +
    '</p></div><p>Заявка зникне з робочого реєстру та черги ВТВ. Відновити її можна протягом 7 діб. Історія операцій збережеться.</p>' +
    warning + '<label><input type="checkbox" name="confirmDelete" required> Підтверджую видалення заявки №' + esc(requestNo(r)) + '</label>', 'Перемістити до кошика'));
  const submit = $('#actionForm button[type="submit"]');
  if (submit) submit.classList.add('danger');
  attachForm(f => perform('/api/operation', requestPayload('cancelRequest', r, { confirmed: f.has('confirmDelete') }), null, 'Заявку переміщено до кошика.'));
}

export { cancelRequestForm, detail, requestForm };
