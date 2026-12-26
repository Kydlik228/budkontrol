import { perform } from '../api/actions.js';
import { photoControls } from '../components/camera.js';
import { attachForm, form, openModal, selectField, textField } from '../components/forms.js';
import { notify } from '../components/notify.js';
import { $, esc, money, people, round, today } from '../lib/format.js';
import {
  RECEIPT_TYPES,
  canForemanEdit,
  isReceipt,
  projectChoices,
  receiptLabel,
  requestNo,
  requestPayload,
  scoped
} from '../lib/model.js';
import { uiState } from '../state.js';

const receiptPreviewUrls = new Set();

function clearReceiptPreviews() {
  for (const url of receiptPreviewUrls) URL.revokeObjectURL(url);
  receiptPreviewUrls.clear();
}

function receiptDuplicates(r) {
  if (!isReceipt(r)) return [];
  const hashes = new Set((r.receipts || []).map(x => x.photo.digest).filter(Boolean));
  return scoped().filter(x => x.id !== r.id && isReceipt(x) && x.stage !== 'returned' && (x.receipts || []).some(y => hashes.has(y.photo.digest))).map(x => x.id);
}

function receiptDuplicateHint(r) {
  const matches = receiptDuplicates(r);
  return matches.length && uiState.role !== 'foreman' ? '<div class="notice duplicate-warning">Однакове фото є також у заявках ' +
    matches.map(x => '№' + x).join(', ') +
    '. Перевірте, чи чек не відшкодовано двічі.</div>' : '';
}

function receiptShortcuts() {
  const labels = {
    materials: 'Матеріали',
    car: 'Заправлення авто',
    generator: 'Генератор'
  };
  return Object.keys(RECEIPT_TYPES).map(type => '<button class="shortcut receipt-shortcut receipt-' + type +
    '" data-act="newReceipt" data-receipt-type="' +
    type +
    '"><span class="shortcut-icon">₴</span><strong>' +
    labels[type] +
    '</strong><small>Відшкодування за чеками</small></button>').join('');
}

function fileUrl(r, file, inline = false) {
  return '/api/file?id=' + r.id + '&amp;key=' + encodeURIComponent(file.key) + (inline ? '&amp;inline=1' : '');
}

function photoLink(r, photo, label = 'Відкрити фото') {
  const preview = ['image/jpeg', 'image/png', 'image/webp', 'image/avif', 'image/heic'].includes(photo.imageType);
  return '<a class="photo-view" href="' + fileUrl(r, photo, preview) + '" target="_blank" rel="noopener">' + (preview ? '<img loading="lazy" data-private="' + fileUrl(r, photo, true) + '" alt="' + esc(label) + '">' : '<span class="photo-placeholder">Фото</span>') +
    '<span>' +
    esc(label) +
    '</span></a>';
}

function receiptDetails(r, compact = false) {
  return '<section class="receipt-detail">' + receiptDuplicateHint(r) + '<div class="receipt-detail-title"><h3>' +
    esc(receiptLabel(r)) +
    ' · ' +
    (r.receipts || []).length +
    ' чеків</h3><b>' +
    money(r.amount) +
    '</b></div><div class="receipt-photo-grid' + (compact ? ' compact-photos' : '') +
    '">' +
    (r.receipts || []).map((x, i) => '<article class="receipt-photo-card"><div class="receipt-photo-caption"><span>Чек №' + (i + 1) +
    '</span><strong>' +
    money(x.amount) +
    '</strong></div>' +
    photoLink(r, x.photo, 'Переглянути чек №' + (i + 1)) +
    '</article>').join('') +
    '</div></section>';
}

function receiptRow(index, existing, r) {
  return '<div class="receipt-edit-row" data-receipt-row="' + index + '" data-existing="' +
    esc(existing?.photo?.key || '') +
    '"><div class="receipt-row-top"><b>Чек <span class="receipt-row-num"></span></b><button type="button" class="btn mini danger" data-remove-receipt="' +
    index +
    '">Видалити</button></div><label class="receipt-amount">Сума чека, грн<input type="number" step="0.01" min="0.01" inputmode="decimal" name="receiptAmount' +
    index +
    '" value="' +
    esc(existing?.amount ?? '') +
    '" placeholder="0,00" required></label>' +
    photoControls() +
    '<small class="error" role="status" data-photo-status></small><div class="receipt-file-state ' + (existing ? 'has-file' : '') +
    '" id="receiptFile' +
    index +
    '">' + (existing ? photoLink(r, existing.photo, 'Фото чека') : 'Фото ще не додано') +
    '</div><button type="button" class="btn mini danger" data-clear-photo ' + (existing ? '' : 'hidden style="display:none"') +
    '>Видалити фото</button></div>';
}

function receiptForm(r = null, type = 'materials') {
  if (uiState.role !== 'foreman' || r && (r.kind !== 'receipt' || !canForemanEdit(r))) return;
  if (!projectChoices(r).length) {
    notify('ВТВ або головний інженер має спочатку закріпити об’єкт за вашою командою.');
    return;
  }
  if (r) type = r.receiptType || 'legacy';
  if (type !== 'legacy' && !Object.hasOwn(RECEIPT_TYPES, type)) {
    notify('Оберіть категорію відшкодування.');
    return;
  }
  if (!r && type === 'legacy') return;
  uiState.receiptSeq = 0;
  const originals = r?.receipts || [],
    clientId = crypto.randomUUID(),
    label = receiptLabel({
      receiptType: type
    });
  openModal(r ? label + ' · №' + esc(requestNo(r)) : label, form('<div class="compact-op"><b>' + esc(people.foreman) + '</b> · ' + esc(uiState.currentUser?.engineer || '') +
    '</div>' +
    selectField('Об’єкт', 'project', projectChoices(r), r?.project) + (r?.note ? '<div class="foreman-return"><b>❗ Коментар ВТВ</b><p>' + esc(r.note) + '</p></div>' : '') +
    '<p class="receipt-instruction">Вкажіть суму кожного чека та додайте його фото.</p><div id="receiptRows">' + (originals.length ? originals.map(x => receiptRow(++uiState.receiptSeq, x, r)).join('') : receiptRow(++uiState.receiptSeq, null, r)) +
    '</div><button type="button" class="btn" id="addReceipt">＋ Додати чек</button><div class="receipt-total"><span>Усього до відшкодування</span><strong id="receiptTotal">0,00 ₴</strong></div><details class="optional-details"><summary>Коментар (необов’язково)</summary>' +
    textField('Коментар', 'description', r?.description || '') +
    '</details><p class="muted receipt-limit">До 15 чеків, одне фото на чек; загалом до 30 МБ.</p>', r ? r.stage === 'returned' ? 'Подати повторно' : 'Зберегти зміни' : 'Подати чеки'), true);
  const box = $('#receiptRows'),
    f = $('#actionForm');
  const rows = () => Array.from(box.querySelectorAll('[data-receipt-row]'));
  const refresh = () => {
    let sum = 0;
    rows().forEach((el, i) => {
      el.querySelector('.receipt-row-num').textContent = i + 1;
      el.querySelector('[data-remove-receipt]').disabled = rows().length === 1;
      const a = Number(el.querySelector('input[type="number"]').value);
      if (Number.isFinite(a) && a > 0) sum += Math.round(a * 100);
    });
    $('#receiptTotal').textContent = money(sum / 100);
    $('#addReceipt').disabled = rows().length >= 15;
  };
  $('#addReceipt').addEventListener('click', () => {
    if (rows().length >= 15) return;
    box.insertAdjacentHTML('beforeend', receiptRow(++uiState.receiptSeq, null, r));
    refresh();
  });
  box.addEventListener('click', e => {
    const b = e.target.closest('[data-remove-receipt]');
    if (!b || rows().length <= 1) return;
    const row = b.closest('[data-receipt-row]');
    const old = row.querySelector('.receipt-file-state').dataset.preview;
    if (old) {
      URL.revokeObjectURL(old);
      receiptPreviewUrls.delete(old);
    }
    row.remove();
    refresh();
  });
  box.addEventListener('click', e => {
    const clear = e.target.closest('[data-clear-photo]');
    if (!clear) return;
    const row = clear.closest('[data-receipt-row]'),
      state = row.querySelector('.receipt-file-state');
    if (state.dataset.preview) {
      URL.revokeObjectURL(state.dataset.preview);
      receiptPreviewUrls.delete(state.dataset.preview);
      delete state.dataset.preview;
    }
    row.dataset.existing = '';
    row.photo = null;
    for (const input of row.querySelectorAll('input[type="file"]')) input.value = '';
    state.classList.remove('has-file');
    state.textContent = 'Додайте нове фото або видаліть цей чек.';
    clear.hidden = true;
    clear.style.display = 'none';
  });
  box.addEventListener('input', refresh);
  attachForm(async fd => {
    const receiptItems = [],
      uploads = new FormData();
    let count = 0,
      totalBytes = 0;
    for (const [i, row] of rows().entries()) {
      const id = row.dataset.receiptRow,
        amount = round(Number(fd.get('receiptAmount' + id))),
        file = row.photo;
      if (!Number.isFinite(amount) || amount <= 0) throw Error('Вкажіть суму чека №' + (i + 1) + '.');
      const item = {
        amount
      };
      if (file) {
        if (file.size > 8000000) throw Error('Фото чека №' + (i + 1) + ' перевищує 8 МБ.');
        totalBytes += file.size;
        item.fileIndex = count++;
        uploads.append('files', file);
      } else if (row.dataset.existing) item.photoKey = row.dataset.existing;
      else throw Error('Додайте фото чека №' + (i + 1) + '.');
      receiptItems.push(item);
    }
    if (totalBytes > 30000000) throw Error('Сумарний розмір фото перевищує 30 МБ.');
    await perform('/api/operation', requestPayload(r ? 'editReceipt' : 'newReceipt', r, {
      clientId,
      project: fd.get('project'),
      receiptType: type === 'legacy' ? undefined : type,
      receiptItems,
      description: fd.get('description'),
      due: r?.due || today()
    }), uploads, 'Чеки передано у ВТВ.', true);
  });
  refresh();
}

export {
  clearReceiptPreviews,
  fileUrl,
  photoLink,
  receiptDetails,
  receiptDuplicateHint,
  receiptForm,
  receiptPreviewUrls,
  receiptShortcuts
};
