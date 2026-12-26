import { perform } from '../api/actions.js';
import {
  attachForm,
  field,
  filesField,
  form,
  openModal,
  reviewForm,
  selectField,
  textField
} from '../components/forms.js';
import { notify } from '../components/notify.js';
import {
  bindWorks,
  readWorkFlags,
  readWorks,
  workDetails,
  workEditor,
  workReviewPicker,
  workSummary
} from '../components/works.js';
import { $, dateFmt, esc, money, round, today } from '../lib/format.js';
import {
  RECEIPT_TYPES,
  available,
  due,
  hasRole,
  isReceipt,
  paid,
  refundable,
  requestNo,
  requestPayload,
  sum,
  teamSort,
  worksOf
} from '../lib/model.js';
import { fullCheck } from '../pages/payments.js';
import { uiState } from '../state.js';
import { fileUrl, receiptDetails } from './receipts.js';

function ptoEditForm(r) {
  if (!hasRole('pto')) return;
  const legacySimple = r.legacy && !r.workItems?.length;
  const basic = selectField('Об’єкт', 'project', [...new Set([r.project, ...uiState.projects])], r.project) +
    selectField('Виконроб', 'person', [...new Set([r.person, ...uiState.members.filter(x => x.role === 'foreman' && x.active).map(x => x.name)])], r.person) +
    field('Дата заявки', 'created', 'date', String(r.created || '').slice(0, 10)) +
    field('Виконавець', 'executor', 'text', r.executor || '') +
    field('Потрібна оплата до', 'due', 'date', r.due || '');
  let items = isReceipt(r) ? '<div class="form-field"><label>Категорія</label><select name="receiptType">' +
    Object.entries(RECEIPT_TYPES).map(([v, l]) => '<option value="' + esc(v) + '" ' + (v === r.receiptType ? 'selected' : '') + '>' + esc(l) + '</option>').join('') +
    '</select></div>' +
    (r.receipts || []).map((x, i) => '<div class="entry"><b>Чек ' + (i + 1) + '</b> ' + (x.photo ? '<a href="' + fileUrl(r, x.photo) + '">Фото</a>' : '') +
    field('Сума, грн', 'receiptAmount' + i, 'number', x.amount, 'min="0.01" step="0.01" required') +
    field('Примітка', 'receiptNote' + i, 'text', x.note || '') +
    '</div>').join('') : legacySimple ? field('Назва робіт', 'title', 'text', r.title, 'required') +
    field('Сума заявки', 'amount', 'number', r.amount, 'min="0.01" step="0.01" required') : workEditor(r);
  openModal('Редагування №' + esc(requestNo(r)), form('<div class="notice">Зміни зберігаються в історії. Для погоджених заявок бухгалтерія отримає завдання на звірку в обліковій програмі.</div>' +
    basic +
    items + (r.stage === 'approved' && !isReceipt(r) ? field('Погоджена сума', 'approved', 'number', r.approved, 'required min="0.01" step="0.01"') : '') +
    textField('Опис', 'description', r.description || '') +
    textField('Примітка ВТВ', 'note', r.note || '') +
    textField('Причина виправлення', 'reason', '', true), 'Зберегти зміни'), true);
  if (!isReceipt(r) && !legacySimple) {
    bindWorks();
  }
  attachForm(f => perform('/api/operation', requestPayload('ptoEdit', r, {
    project: f.get('project'),
    person: f.get('person'),
    created: f.get('created'),
    due: f.get('due'),
    executor: f.get('executor'),
    description: f.get('description'),
    note: f.get('note'),
    reason: f.get('reason'),
    approved: Number(f.get('approved')),
    ...(isReceipt(r) ? {
      receiptType: f.get('receiptType'),
      receipts: r.receipts.map((x, i) => ({
        amount: Number(f.get('receiptAmount' + i)),
        note: f.get('receiptNote' + i)
      }))
    } : legacySimple ? {
      title: f.get('title'),
      amount: Number(f.get('amount'))
    } : {
      workItems: readWorks(f)
    })
  }), null, 'Зміни збережено.', true));
}

function reportEditForm(r, id) {
  const p = r.reports.find(x => x.id === id);
  if (!hasRole('pto') || !p || p.state === 'moved') return;
  openModal('Виправити розписку · №' + esc(requestNo(r)), form('<div class="notice">Попередні дані зберігаються. Якщо звіт погоджено, бухгалтерія отримає завдання на звірку.</div>' +
    field('Сума розписки', 'amount', 'number', p.amount, 'required min="0.01" step="0.01"') +
    field('Дата розписки', 'date', 'date', String(p.date || '').slice(0, 10)) +
    textField('Примітка', 'note', p.note || '') +
    textField('Причина виправлення', 'reason', '', true), 'Зберегти'));
  attachForm(f => perform('/api/operation', requestPayload('editReport', r, {
    reportId: id,
    amount: Number(f.get('amount')),
    date: f.get('date'),
    note: f.get('note'),
    reason: f.get('reason')
  }), null, 'Розписку виправлено.', true));
}

function transferForm(r, id) {
  const p = r.reports.find(x => x.id === id);
  if (!hasRole('pto') || !p || !['accepted', 'pending'].includes(p.state)) return;
  const candidates = uiState.requests.filter(x => x.id !== r.id && !isReceipt(x) && x.stage === 'approved' && !x.legacy?.missingRequired).sort((a, b) => (a.person !== r.person) - (b.person !== r.person) || teamSort(a, b));
  if (!candidates.length) {
    notify('Немає інших погоджених заявок.');
    return;
  }
  let count = 2;
  function rows() {
    return Array.from({
      length: count
    }, (_, i) => '<div class="entry"><label>Заявка ' + (i + 1) + '<select name="target' + i + '" aria-label="Заявка ' + (i + 1) +
      '"><option value="">Не вибрано</option>' +
      candidates.map(x => '<option value="' + x.id + '">№' + esc(requestNo(x)) + ' · ' + esc(x.person) + ' · ' + esc(x.project) +
      ' · ' +
      esc(workSummary(x)) +
      '</option>').join('') +
      '</select></label>' +
      field('Сума, грн', 'part' + i, 'number', '', 'min="0.01" step="0.01"') +
      '</div>').join('');
  }
  openModal('Перенести розписку · №' + esc(requestNo(r)), form('<div class="notice"><b>Сума: ' + money(p.amount) + '</b> · Дата ' + dateFmt(p.date) +
    '<p>Розподіліть повну суму між однією або кількома заявками. Бухгалтерія отримає завдання на коригування в обліковій програмі.</p></div><div id="transferRows">' +
    rows() +
    '</div><button class="btn mini" type="button" id="addAllocation">+ Додати заявку</button><p><label><input type="checkbox" name="crossForeman"> Дозволяю перенести документи до іншого виконроба</label></p>' +
    textField('Причина перенесення', 'reason', '', true), 'Перенести'), true);
  $('#addAllocation').addEventListener('click', () => {
    if (count >= 10) return;
    const old = new FormData($('#actionForm'));
    count++;
    $('#transferRows').innerHTML = rows();
    for (let i = 0; i < count - 1; i++) {
      const a = $('[name="target' + i + '"]'),
        b = $('[name="part' + i + '"]');
      if (a) a.value = old.get('target' + i) || '';
      if (b) b.value = old.get('part' + i) || '';
    }
  });
  attachForm(f => {
    const targets = [];
    for (let i = 0; i < count; i++) {
      const raw = f.get('target' + i),
        val = f.get('part' + i);
      if (!raw && !val) continue;
      const x = candidates.find(t => t.id === Number(raw));
      if (!x || !(Number(val) > 0)) throw Error('Заповніть заявку та суму.');
      targets.push({
        id: x.id,
        version: x.version,
        amount: Number(val)
      });
    }
    if (round(sum(targets.map(x => x.amount))) !== round(p.amount)) throw Error('Розподіл має точно дорівнювати ' + money(p.amount));
    return perform('/api/operation', requestPayload('transferReport', r, {
      reportId: id,
      targets,
      reason: f.get('reason'),
      crossForeman: f.get('crossForeman') === 'on'
    }), null, 'Розписку перенесено. Бухгалтерію повідомлено.', true);
  });
}

function correct1cForm(r, id) {
  const c = (r.corrections || []).find(x => x.id === id);
  if (!hasRole('accountant') || !c || c.posting) return;
  openModal('Підтвердити коригування в обліковій програмі', form('<div class="notice">' + esc(c.detail) + '</div><p>' + esc(c.reason) + '</p>' +
    field('Номер документа в обліковій програмі (необов’язково)', 'reference', 'text', '', 'maxlength="120"'), 'Підтвердити'));
  attachForm(f => perform('/api/operation', requestPayload('correct1c', r, {
    correctionId: id,
    reference: f.get('reference')
  }), null, 'Коригування в обліковій програмі підтверджено.'));
}

function actForm(action, r, pid) {
  const isOwn = uiState.role === 'foreman' && r.own,
    p = r.reports.find(x => x.id === pid);
  let title, fields, submit, handler;
  const amt = (label, max, value = max) => field(label, 'amount', 'number', value, 'required min="0.01" step="0.01" max="' + max + '"');
  const getAmount = (f, max) => {
    const a = round(Number(f.get('amount')));
    if (!(a > 0 && a <= max)) throw Error('Сума має бути від 0,01 до ' + money(max));
    return a;
  };
  if (action === 'approve' && hasRole('pto') && r.stage === 'new') {
    title = 'Погодження заявки';
    fields = (isReceipt(r) ? '<div class="notice">Погодження всіх ' + r.receipts.length + ' чеків на <b>' + money(r.amount) +
      '</b>. Після погодження звіт буде створено автоматично та передано в бухгалтерію для проведення в обліковій програмі. Якщо суми не збігаються — поверніть заявку.</div>' : amt('Погоджена сума, грн', r.amount)) +
      textField('Коментар ВТВ', 'note') +
      workReviewPicker(r);
    submit = isReceipt(r) ? 'Погодити чеки' : 'Погодити';
    handler = f => perform('/api/operation', requestPayload('approve', r, {
      amount: isReceipt(r) ? r.amount : getAmount(f, r.amount),
      note: f.get('note'),
      workFlags: readWorkFlags(f)
    }), null, isReceipt(r) ? 'Чеки погоджено. Передано до бухгалтерії для проведення.' : 'Заявку передано на оплату.', true);
  } else if (action === 'return' && hasRole('pto') && r.stage === 'new') {
    title = '❗ Повернення заявки';
    fields = textField('Що потрібно виправити?', 'note', '', true) + workReviewPicker(r);
    submit = 'Повернути виконробу';
    handler = f => perform('/api/operation', requestPayload('return', r, {
      note: f.get('note'),
      workFlags: readWorkFlags(f)
    }), null, 'Заявку повернуто виконробу.', true);
  } else if (action === 'pay' && hasRole('accountant') && r.stage === 'approved' && due(r) > 0) {
    title = 'Фіксація оплати';
    fields = '<div class="notice">Залишок до оплати: ' + money(due(r)) + '</div>' + fullCheck('modal') +
      amt('Фактична сума оплати, грн', due(r)) +
      field('Дата оплати', 'date', 'date', today(), 'required max="' + today() + '"') +
      selectField('Спосіб оплати', 'method', ['Безготівково', 'Готівка']) +
      textField('Коментар / номер документа', 'note');
    submit = 'Зберегти оплату';
    handler = f => perform('/api/operation', requestPayload('pay', r, {
      amount: f.has('payFull') ? due(r) : getAmount(f, due(r)),
      date: f.get('date'),
      method: f.get('method'),
      note: f.get('note')
    }), null, 'Оплату зафіксовано.', true);
  } else if (action === 'report' && isOwn && (uiState.role !== 'foreman' || r.own) && available(r) > 0) {
    title = 'Новий звіт по заявці';
    fields = '<div class="notice">Доступно для звітування: ' + money(available(r)) + '<br>Отримав: ' + money(paid(r)) + (due(r) > 0 ? '<br>Звіт можна подати до оплати.' : '') +
      '</div>' +
      amt('Фактично витрачено, грн', available(r)) +
      textField('Коментар (необов’язково)', 'note') +
      filesField();
    submit = 'Передати звіт у ВТВ';
    handler = f => perform('/api/operation', requestPayload('report', r, {
      amount: getAmount(f, available(r)),
      note: f.get('note')
    }), f, 'Звіт передано на перевірку.');
  } else if ((action === 'acceptReport' || action === 'rejectReport') && hasRole('pto') && p?.state === 'pending') {
    let accept = action === 'acceptReport';
    title = accept ? 'Погодження звіту' : 'Повернення звіту';
    fields = '<div class="notice">Сума звіту: ' + money(p.amount) + '</div>' +
      textField('Коментар ВТВ', 'note', '', !accept);
    submit = accept ? 'Погодити звіт' : 'Повернути звіт';
    handler = f => perform('/api/operation', requestPayload(action, r, {
      reportId: p.id,
      note: f.get('note')
    }), null, accept ? 'Звіт погоджено.' : 'Звіт повернуто.', true);
  } else if (action === 'refund' && hasRole('accountant') && refundable(r) > 0) {
    title = 'Повернення залишку';
    fields = amt('Сума повернених коштів', refundable(r)) +
      field('Дата повернення', 'date', 'date', today(), 'required max="' + today() + '"') +
      textField('Підстава', 'note', '', true);
    submit = 'Зафіксувати повернення';
    handler = f => perform('/api/operation', requestPayload('refund', r, {
      amount: getAmount(f, refundable(r)),
      date: f.get('date'),
      note: f.get('note')
    }), null, 'Повернення зафіксовано.', true);
  }
  if (!handler) return;
  const reviewDetails = isReceipt(r) ? receiptDetails(r, true) : ['approve', 'return'].includes(action) ? '' : p && ['acceptReport', 'rejectReport'].includes(action) ? '<section class="receipt-detail"><h3>Документи звіту</h3>' + ((p.attachments || []).map(x => '<a class="btn mini" href="' + fileUrl(r, x) + '">' + esc(x.name) + '</a>').join(' ') || '<p class="muted">Немає документів.</p>') + (p.note ? '<p>' + esc(p.note) + '</p>' : '') +
    '</section>' : '<details class="review-works"><summary>Переглянути ' + worksOf(r).length + ' позицій робіт</summary>' +
    workDetails(r) +
    '</details>';
  openModal(title, reviewForm('<div class="compact-op"><b>№' + esc(requestNo(r)) + ' · ' + esc(r.project) + '</b><div class="muted">' +
    esc(r.person) +
    ' · ' +
    esc(workSummary(r)) +
    '</div></div>' +
    fields, submit, reviewDetails), isReceipt(r) || ['approve', 'return'].includes(action));
  attachForm(handler);
}

export { actForm, correct1cForm, ptoEditForm, reportEditForm, transferForm };
