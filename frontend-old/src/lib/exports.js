import { notify } from '../components/notify.js';
import { lineAmount } from '../components/works.js';
import { ledgerRows, viewRequests } from '../pages/registry.js';
import { uiState } from '../state.js';
import { dateFmt, now } from './format.js';
import {
  ENGINEERS,
  due,
  engineerOf,
  filtered,
  isReceipt,
  outstanding,
  paid,
  postingEntries,
  receiptLabel,
  reported,
  requestNo,
  status,
  statuses,
  worksOf
} from './model.js';
import { createXlsx } from './xlsx.js';

function exportCSV() {
  const rows = [['№ заявки', 'Головний інженер', 'Виконроб', 'Виконавець', 'Назва об’єкта', 'Дата заявки', 'Тип заявки', 'Назва роботи / чеки', 'Одиниця виміру', 'Кількість', 'Ціна за од.', 'Сума за роботу', 'Сума заявки', 'Погоджено', 'Отримав', 'Дата останньої видачі', 'Треба отримати', 'Відзвітував', 'Дата погодження останнього звіту', 'Треба відзвітувати', 'Статус', 'Облікова програма'], ...filtered(viewRequests()).map(r => [requestNo(r), engineerOf(r), r.person, r.executor || '', r.project, dateFmt(r.created), isReceipt(r) ? receiptLabel(r) : 'Роботи', isReceipt(r) ? (r.receipts || []).length + ' чеків' : worksOf(r).map(w => w.title).join(' | '), worksOf(r).map(w => w.unit || '').join(' | '), worksOf(r).map(w => w.quantity ?? '').join(' | '), worksOf(r).map(w => w.price ?? '').join(' | '), worksOf(r).map(w => lineAmount(w) ?? '').join(' | '), r.amount, r.approved, paid(r), dateFmt(r.payments.at(-1)?.date), r.stage === 'approved' ? due(r) : '', reported(r), dateFmt(isReceipt(r) ? r.review : r.reports.filter(x => x.state === 'accepted').at(-1)?.review), outstanding(r), statuses[status(r)], postingEntries(r).length ? postingEntries(r).every(p => p.posting) ? 'Проведено' : 'Очікує' : ''])];
  let csv = '\ufeff' + rows.map(row => row.map(v => {
    let s = String(v);
    if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
    return '"' + s.replaceAll('"', '""') + '"';
  }).join(';')).join('\r\n');
  let url = URL.createObjectURL(new Blob([csv], {
      type: 'text/csv;charset=utf-8'
    })),
    a = document.createElement('a');
  a.href = url;
  a.download = 'budkontrol-reiestr.csv';
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  notify('Реєстр експортовано у CSV.');
}

function exportLedger() {
  const type = uiState.view,
    rows = ledgerRows(type),
    data = [['Дата', '№ заявки', 'Виконроб', 'Назва об’єкта', 'Сума', 'Примітка / кому за що', 'Поточний залишок'], ...rows.map(({
      r,
      x
    }) => [dateFmt(x.date), requestNo(r), r.person, r.project, x.amount, x.note, type === 'issued' ? due(r) : outstanding(r)])];
  const csv = '\ufeff' + data.map(row => row.map(v => {
    let s = String(v ?? '');
    if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
    return '"' + s.replaceAll('"', '""') + '"';
  }).join(';')).join('\r\n');
  let url = URL.createObjectURL(new Blob([csv], {
      type: 'text/csv;charset=utf-8'
    })),
    a = document.createElement('a');
  a.href = url;
  a.download = 'budkontrol-' + type + '.csv';
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  notify('Журнал експортовано у CSV.');
}

const snapshot = () => ({
  format: 'budkontrol-demo-backup',
  version: 1,
  createdAt: now(),
  requests: JSON.parse(JSON.stringify(uiState.requests)),
  directory: JSON.parse(JSON.stringify(uiState.directory)),
  projects: JSON.parse(JSON.stringify(uiState.projectCatalog))
});

function fileDownload(blob, name) {
  const url = URL.createObjectURL(blob),
    a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

function downloadBackupJson() {
  const s = snapshot();
  fileDownload(new Blob([JSON.stringify(s, null, 2)], {
    type: 'application/json'
  }), 'budkontrol-backup.json');
  notify('JSON підготовлено для завантаження.');
}

function downloadBackupExcel() {
  const s = snapshot();
  fileDownload(createXlsx(backupSheets(s)), 'budkontrol-backup.xlsx');
  notify('Excel підготовлено для завантаження.');
}

// Workbook contains one row per request, plus separate detailed operation and work sheets.
function backupSheets(s) {
  const r = s.requests,
    team = q => q.engineer && ENGINEERS.includes(q.engineer) ? q.engineer : s.directory.find(x => x.name === q.person)?.engineer || 'Не призначено';
  const hdr = ['№ заявки', 'Головний інженер', 'Виконроб', 'Об’єкт', 'Дата заявки', 'Виконавець', 'Роботи', 'Сума заявки', 'Погоджено', 'Отримав', 'Треба отримати', 'Відзвітував', 'Треба відзвітувати', 'Статус', 'Дата погодження', 'Дата необхідної оплати', 'Додатковий опис', 'Коментар ВТВ', 'Документи'];
  const row = q => [q.id, team(q), q.person, q.project, q.created, q.executor || '', worksOf(q).map(w => w.title).join(' | '), q.amount, q.approved, paid(q), due(q), reported(q), outstanding(q), statuses[status(q)], q.review || '', q.due || '', q.description || '', q.note || '', q.files.join(' | ')];
  return [...[...ENGINEERS, 'Не призначено'].map(e => ({
    name: 'Реєстр ' + e,
    rows: [hdr, ...r.filter(q => team(q) === e).map(row)]
  })), {
    name: 'Роботи',
    rows: [['№ заявки', 'Головний інженер', 'Виконроб', '№ позиції', 'Найменування робіт', 'Од. виміру', 'Кількість', 'Ціна за од.', 'Сума'], ...r.flatMap(q => worksOf(q).map((w, i) => [q.id, team(q), q.person, i + 1, w.title, w.unit, w.quantity, w.price, lineAmount(w)]))]
  }, {
    name: 'Видано',
    rows: [['№ заявки', 'Інженер', 'Виконроб', 'Об’єкт', 'Дата', 'Сума', 'Спосіб', 'Примітка'], ...r.flatMap(q => q.payments.map(x => [q.id, team(q), q.person, q.project, x.date, x.amount, x.method, x.note]))]
  }, {
    name: 'Відзвітовано',
    rows: [['№ заявки', 'Інженер', 'Виконроб', 'Об’єкт', 'Дата', 'Сума', 'Статус', 'Коментар', 'Дата рішення', 'Примітка ВТВ', 'Документи'], ...r.flatMap(q => q.reports.map(x => [q.id, team(q), q.person, q.project, x.date, x.amount, {
      pending: 'На перевірці',
      accepted: 'Погоджено',
      rejected: 'Повернуто'
    }[x.state], x.note, x.review, x.comment, x.files.join(' | ')]))]
  }, {
    name: 'Архів повернень',
    rows: [['№ заявки', 'Інженер', 'Виконроб', 'Дата', 'Сума', 'Примітка'], ...r.flatMap(q => q.refunds.map(x => [q.id, team(q), q.person, x.date, x.amount, x.note]))]
  }, {
    name: 'Чеки',
    rows: [['№', 'Об’єкт', 'Виконроб', 'Вид', 'Сума', 'Фото'], ...r.flatMap(q => (q.receipts || []).map(x => [q.id, q.project, q.person, receiptLabel(q), x.amount, x.photo.name]))]
  }, {
    name: 'Облікова програма',
    rows: [['№', 'Сума', 'Дата', 'Бухгалтер', 'Документ'], ...r.flatMap(q => postingEntries(q).map(x => [q.id, x.amount, x.posting?.date || 'Очікує', x.posting?.actor || '', x.posting?.reference || '']))]
  }, {
    name: 'Коригування',
    rows: [['№', 'Дата', 'Причина', 'Деталі', 'Проведено'], ...r.flatMap(q => (q.corrections || []).map(x => [q.id, x.date, x.reason, x.detail, x.posting?.date || 'Очікує']))]
  }, {
    name: 'Історія',
    rows: [['№ заявки', 'Дата', 'Користувач', 'Роль', 'Дія'], ...r.flatMap(q => q.history.map(x => [q.id, x.date, x.actor, x.role, x.action]))]
  }, {
    name: 'Виконроби',
    rows: [['ПІБ', 'Головний інженер'], ...s.directory.map(x => [x.name, x.engineer])]
  }, {
    name: 'Об’єкти',
    rows: [['Назва об’єкта', 'Додав', 'Дата'], ...(s.projects || []).map(x => [x.name, x.addedBy, x.date])]
  }];
}

export {
  backupSheets,
  downloadBackupExcel,
  downloadBackupJson,
  exportCSV,
  exportLedger,
  fileDownload,
  snapshot
};
