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
import { ledgerRows, viewRequests } from './registry.js';
import { dateFmt, now } from './format.js';
import { lineAmount } from './works.js';
import { notify } from './render.js';
import { uiState } from './state.js';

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
const xmlEscape = s => String(s ?? '').replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, '').replace(/[&<>"']/g, c => ({
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&apos;'
})[c]);

function excelCol(i) {
  let s = '';
  for (i++; i; i = Math.floor((i - 1) / 26)) s = String.fromCharCode(65 + (i - 1) % 26) + s;
  return s;
}

function createXlsx(sheets) {
  const prefix = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
    ns = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
    rel = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
  const files = {};
  files['[Content_Types].xml'] = prefix +
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' +
    sheets.map((_, i) => '<Override PartName="/xl/worksheets/sheet' + (i + 1) +
    '.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>').join('') +
    '</Types>';
  files['_rels/.rels'] = prefix +
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="' +
    rel +
    '/officeDocument" Target="xl/workbook.xml"/></Relationships>';
  files['xl/workbook.xml'] = prefix + '<workbook xmlns="' + ns + '" xmlns:r="' + rel + '"><sheets>' +
    sheets.map((s, i) => '<sheet name="' + xmlEscape(s.name) + '" sheetId="' + (i + 1) + '" r:id="rId' + (i + 1) + '"/>').join('') +
    '</sheets></workbook>';
  files['xl/_rels/workbook.xml.rels'] = prefix +
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
    sheets.map((_, i) => '<Relationship Id="rId' + (i + 1) + '" Type="' + rel + '/worksheet" Target="worksheets/sheet' + (i + 1) +
    '.xml"/>').join('') +
    '</Relationships>';
  sheets.forEach((s, i) => {
    const max = Math.max(1, ...s.rows.map(r => r.length)),
      range = 'A1:' + excelCol(max - 1) + Math.max(1, s.rows.length);
    files['xl/worksheets/sheet' + (i + 1) + '.xml'] = prefix + '<worksheet xmlns="' + ns + '"><dimension ref="' + range +
      '"/><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>' + Array.from({
      length: max
    }, (_, j) => '<col min="' + (j + 1) + '" max="' + (j + 1) + '" width="' + (j === 0 ? 13 : 24) + '" customWidth="1"/>').join('') + '</cols><sheetData>' + s.rows.map((r, j) => '<row r="' + (j + 1) + '">' + r.map((v, k) => {
      const a = excelCol(k) + (j + 1);
      return typeof v === 'number' && Number.isFinite(v) ? '<c r="' + a + '"><v>' + v + '</v></c>' : '<c r="' + a +
        '" t="inlineStr"><is><t xml:space="preserve">' + xmlEscape(v) + '</t></is></c>';
    }).join('') + '</row>').join('') + '</sheetData><autoFilter ref="' + range + '"/></worksheet>';
  });
  return zipStore(files);
}
// Standard ZIP with uncompressed UTF-8 OOXML members and CRC-32.

function zipStore(files) {
  const encoder = new TextEncoder(),
    chunks = [],
    central = [];
  let offset = 0,
    centralSize = 0;
  const crcTable = Array.from({
    length: 256
  }, (_, i) => {
    let c = i;
    for (let j = 0; j < 8; j++) c = c & 1 ? 0xedb88320 ^ c >>> 1 : c >>> 1;
    return c >>> 0;
  });
  const crc = b => {
    let c = 0xffffffff;
    for (const x of b) c = crcTable[(c ^ x) & 255] ^ c >>> 8;
    return (c ^ 0xffffffff) >>> 0;
  };
  for (const [name, value] of Object.entries(files)) {
    const n = encoder.encode(name),
      data = encoder.encode(value),
      c = crc(data),
      h = new Uint8Array(30),
      v = new DataView(h.buffer);
    v.setUint32(0, 0x04034b50, true);
    v.setUint16(4, 20, true);
    v.setUint16(6, 0x800, true);
    v.setUint32(14, c, true);
    v.setUint32(18, data.length, true);
    v.setUint32(22, data.length, true);
    v.setUint16(26, n.length, true);
    chunks.push(h, n, data);
    const ch = new Uint8Array(46),
      cv = new DataView(ch.buffer);
    cv.setUint32(0, 0x02014b50, true);
    cv.setUint16(4, 20, true);
    cv.setUint16(6, 20, true);
    cv.setUint16(8, 0x800, true);
    cv.setUint32(16, c, true);
    cv.setUint32(20, data.length, true);
    cv.setUint32(24, data.length, true);
    cv.setUint16(28, n.length, true);
    cv.setUint32(42, offset, true);
    central.push(ch, n);
    centralSize += ch.length + n.length;
    offset += h.length + n.length + data.length;
  }
  const end = new Uint8Array(22),
    ev = new DataView(end.buffer),
    count = Object.keys(files).length;
  ev.setUint32(0, 0x06054b50, true);
  ev.setUint16(8, count, true);
  ev.setUint16(10, count, true);
  ev.setUint32(12, centralSize, true);
  ev.setUint32(16, offset, true);
  return new Blob([...chunks, ...central, end], {
    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
  });
}

function backupPage() {
  return '<button data-act="backupExcel">Excel</button> <button data-act="backupJson">JSON</button>';
}
export {
  backupPage,
  backupSheets,
  createXlsx,
  downloadBackupExcel,
  downloadBackupJson,
  exportCSV,
  exportLedger,
  fileDownload,
  snapshot
};
