import { WORK_LIMIT, isReceipt, quantityFmt, receiptLabel, worksOf } from './model.js';
import { $, esc, money, round } from './format.js';
import { receiptDetails } from './receipts.js';
const lineAmount = w => Number.isFinite(w.price) && Number.isFinite(w.quantity) ? Math.round(w.quantity * Math.round(w.price * 100)) / 100 : null;
const pricedTotal = items => items.reduce((a, w) => a + Math.round((lineAmount(w) ?? 0) * 100), 0) / 100;
const workVolume = r => {
  if (isReceipt(r)) return (r.receipts || []).length + ' чеків';
  const w = worksOf(r);
  return w.length > 1 ? w.length + ' позицій' : w[0]?.unit && Number.isFinite(w[0]?.quantity) && w[0].quantity > 0 ? quantityFmt(w[0].quantity) + ' ' + w[0].unit : 'не вказано';
};
const volumeLine = r => '<p class="work-volume"><span>' + (isReceipt(r) ? 'Чеки:' : worksOf(r).length > 1 ? 'Роботи:' : 'Обсяг:') +
  '</span> <b>' +
  esc(workVolume(r)) +
  '</b></p>';
const workSummary = r => isReceipt(r) ? receiptLabel(r) : worksOf(r).length > 1 ? worksOf(r)[0].title + ' та ще ' + (worksOf(r).length - 1) : r.title;
const markedWork = (r, i) => Array.isArray(r?.workFlags) && r.workFlags.includes(i + 1);
const workFlagSummary = r => Array.isArray(r?.workFlags) && r.workFlags.length ? 'Зауваження ВТВ до робіт: ' + r.workFlags.map(n => '№' + n).join(', ') : '';

function workReviewPicker(r) {
  if (isReceipt(r) || !worksOf(r).length) return '';
  return '<fieldset class="work-review-picker"><legend>Роботи з зауваженнями</legend><p class="muted">Позначте рядки, яких стосується коментар. Інші залишаться без виділення.</p><div class="work-review-list">' +
    worksOf(r).map((w, i) => '<label class="work-review-option"><input type="checkbox" name="workFlags" value="' + (i + 1) + '" ' + (markedWork(r, i) ? 'checked' : '') +
    '><span class="work-review-name"><b>№' + (i + 1) +
    ' · ' +
    esc(w.title) +
    '</b><small>' +
    quantityFmt(w.quantity) +
    ' ' +
    esc(w.unit || '') + (Number.isFinite(w.price) ? ' × ' + money(w.price) : '') +
    '</small></span><strong>' + (lineAmount(w) !== null ? money(lineAmount(w)) : '—') +
    '</strong></label>').join('') +
    '</div></fieldset>';
}
const readWorkFlags = f => f.getAll('workFlags').map(Number);

function workDetails(r) {
  if (isReceipt(r)) return receiptDetails(r, true);
  const w = worksOf(r);
  return '<section class="work-detail"><h3>Перелік робіт (' + w.length +
    ')</h3><div class="work-detail-scroll"><table><thead><tr><th>№</th><th>Назва роботи</th><th>Од. виміру</th><th>Кількість</th><th>Ціна за од.</th><th>Сума</th></tr></thead><tbody>' +
    w.map((x, i) => '<tr' + (markedWork(r, i) ? ' class="work-flagged"' : '') + '><td>' + (i + 1) + '</td><td>' + esc(x.title) + (markedWork(r, i) ? '<div class="work-flag-label">Зауваження ВТВ</div>' : '') +
    '</td><td>' +
    esc(x.unit || '—') +
    '</td><td>' +
    quantityFmt(x.quantity) +
    '</td><td>' + (Number.isFinite(x.price) ? money(x.price) : '—') +
    '</td><td>' + (lineAmount(x) !== null ? money(lineAmount(x)) : '—') +
    '</td></tr>').join('') +
    '</tbody></table></div></section>';
}

function workEditor(r) {
  const existing = worksOf(r),
    count = Math.max(1, Math.min(existing.length, WORK_LIMIT));
  return '<div class="work-editor"><div class="work-editor-title"><h3>Перелік робіт</h3><span><span id="workCount">' +
    count +
    '</span> із 15</span></div><p class="muted">Вкажіть роботи на об’єкті. Суми розраховуються автоматично.</p><div class="work-table-head priced-head"><span>№</span><span>Найменування робіт</span><span>Од. виміру</span><span>Кількість</span><span>Ціна за од., грн</span><span>Сума, грн</span></div><datalist id="workUnits">' +
    ['м²', 'м³', 'м.п.', 'м', 'шт.', 'год.', 'днів', 'зміна', 'комплект'].map(u => '<option value="' + u + '">').join('') +
    '</datalist>' + Array.from({
    length: count
  }, (_, i) => workRow(r, existing, i)).join('') + '<button type="button" class="btn" id="addWork" style="width:100%;margin:12px 0;min-height:44px;' + (count >= WORK_LIMIT ? 'display:none' : '') + '" ' + (count >= WORK_LIMIT ? 'hidden disabled' : '') + '>＋ Додати роботу</button><div class="request-total"><span>Загальна сума заявки</span><output id="requestTotal">0,00 ₴</output></div></div>';
}

function workRow(r, existing, i) {
  const w = existing[i] || {},
    n = i + 1;
  return '<div class="work-edit-row priced-row' + (markedWork(r, i) ? ' work-flagged' : '') +
    '"><span class="work-row-num"' + (markedWork(r, i) ? ' title="Зауваження ВТВ"' : '') +
    '>' +
    n +
    '</span><label class="work-name"><span>Робота ' +
    n + (markedWork(r, i) ? ' · Зауваження ВТВ' : '') +
    '</span><input aria-label="Назва роботи ' +
    n +
    '" name="title' +
    n +
    '" value="' +
    esc(w.title || '') +
    '" type="text" maxlength="160" placeholder="Наприклад, штукатурення стін"></label><label class="work-unit"><span>Од. виміру</span><input aria-label="Одиниця виміру ' +
    n +
    '" name="unit' +
    n +
    '" value="' +
    esc(w.unit || '') +
    '" maxlength="30" list="workUnits" placeholder="м²"></label><label class="work-quantity"><span>Кількість</span><input aria-label="Кількість ' +
    n +
    '" name="quantity' +
    n +
    '" value="' +
    esc(w.quantity ?? '') +
    '" type="number" min="0.000001" step="any" inputmode="decimal" placeholder="0"></label><label class="work-price"><span>Ціна за од., грн</span><input aria-label="Ціна за одиницю ' +
    n +
    '" name="price' +
    n +
    '" value="' +
    esc(w.price ?? '') +
    '" type="number" min="0" step="0.01" inputmode="decimal" placeholder="0.00"></label><div class="work-calc"><span>Сума</span><output id="line' +
    n +
    '">0,00 ₴</output></div></div>';
}

function bindWorks() {
  const form = $('#actionForm'),
    add = $('#addWork');
  form.addEventListener('input', refreshTotals);
  refreshTotals();
  add.onclick = () => {
    const i = form.querySelectorAll('.work-edit-row').length;
    if (i >= WORK_LIMIT) return;
    add.insertAdjacentHTML('beforebegin', workRow(null, [], i));
    $('#workCount').textContent = i + 1;
    if (i + 1 === WORK_LIMIT) add.remove();
    form.elements.namedItem('title' + (i + 1)).focus();
  };
}

function readWorks(f) {
  const rows = [];
  for (let i = 1; i <= WORK_LIMIT; i++) {
    const title = String(f.get('title' + i) || '').trim(),
      unit = String(f.get('unit' + i) || '').trim(),
      raw = String(f.get('quantity' + i) ?? '').trim(),
      rawPrice = String(f.get('price' + i) ?? '').trim();
    if (!title && !unit && !raw && !rawPrice) continue;
    const quantity = Number(raw),
      price = Number(rawPrice);
    if (!title || title.length > 160 || !unit || unit.length > 30 || !raw || !Number.isFinite(quantity) || quantity <= 0 || !rawPrice || !Number.isFinite(price) || price < 0 || !Number.isFinite(quantity * price)) throw Error('Рядок ' + i +
      ': заповніть роботу, одиницю, кількість і ціну.');
    rows.push({
      title,
      unit,
      quantity,
      price: round(price)
    });
  }
  if (!rows.length) throw Error('Заповніть хоча б один рядок робіт.');
  return rows;
}

function refreshTotals() {
  let total = 0;
  for (let i = 1; i <= WORK_LIMIT; i++) {
    const q = Number($('[name="quantity' + i + '"]')?.value),
      p = Number($('[name="price' + i + '"]')?.value),
      v = Number.isFinite(q * p) && q > 0 && p >= 0 ? Math.round(q * Math.round(p * 100)) / 100 : 0;
    const out = $('#line' + i);
    if (out) out.textContent = money(v);
    total += v;
  }
  if ($('#requestTotal')) $('#requestTotal').textContent = money(round(total));
}
export {
  bindWorks,
  lineAmount,
  readWorkFlags,
  readWorks,
  volumeLine,
  workDetails,
  workEditor,
  workFlagSummary,
  workReviewPicker,
  workSummary,
  workVolume
};
