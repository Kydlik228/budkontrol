import { clearReceiptPreviews } from './receipts.js';
import { $, esc } from './format.js';
import { uiState } from './state.js';
import { photoControls } from './camera.js';

function openModal(title, body, wide = false) {
  clearReceiptPreviews();
  $('#dialog').classList.toggle('wide-work-modal', wide);
  $('#modal').innerHTML = '<div class="modal-head"><h2>' + (uiState.training ? '<span class="test-tag">ТЕСТ</span> ' : '') + title +
    '</h2><button class="close" aria-label="Закрити" data-act="close">×</button></div>' +
    body;
  if (!$('#dialog').open) $('#dialog').showModal();
}

function field(label, name, type = 'text', value = '', extra = '') {
  return '<div class="form-field"><label for="f-' + name + '">' + label + '</label><input id="f-' + name + '" name="' +
    name +
    '" type="' +
    type +
    '" value="' +
    esc(value) +
    '" ' +
    extra +
    '></div>';
}

function textField(label, name, val = '', required = false) {
  return '<div class="form-field"><label for="f-' + name + '">' + label + '</label><textarea id="f-' + name +
    '" name="' +
    name +
    '" ' + (required ? 'required' : '') +
    '>' +
    esc(val) +
    '</textarea></div>';
}

function selectField(label, name, options, val = '') {
  return '<div class="form-field"><label for="f-' + name + '">' + label + '</label><select id="f-' + name +
    '" name="' +
    name +
    '">' +
    options.map(x => '<option ' + (x === val ? 'selected' : '') + '>' + esc(x) + '</option>').join('') +
    '</select></div>';
}

function form(content, submit, handler) {
  return '<form id="actionForm">' + content +
    '<p class="error" id="formError" role="alert"></p><div class="form-actions"><button type="button" class="btn" data-act="close">Скасувати</button><button type="submit" class="btn primary">' +
    submit +
    '</button></div></form>';
}

function reviewForm(content, submit, details = '') {
  return '<form id="actionForm">' + content +
    '<p class="error" id="formError" role="alert"></p><div class="form-actions review-actions"><button type="button" class="btn" data-act="close">Скасувати</button><button type="submit" class="btn primary">' +
    submit +
    '</button></div>' +
    details +
    '</form>';
}

function attachForm(handler) {
  $('#actionForm').addEventListener('submit', async e => {
    e.preventDefault();
    if (uiState.busy) return;
    const f = new FormData(e.target);
    try {
      if ([...e.target.querySelectorAll('[data-photos],[data-receipt-row]')].some(b => b.reading)) throw Error('Дочекайтеся завершення обробки фото.');
      for (const file of e.target.querySelector('[data-photos]')?.photos || []) f.append('files', file);
      await handler(f);
    } catch (err) {
      const el = $('#formError');
      if (el) el.textContent = err.message;
    }
  });
}

function filesField() {
  return '<div class="form-field" data-photos>' + photoControls(true) +
    '<small class="error" role="status" data-photo-status></small><div class="receipt-photo-grid" data-previews></div><label class="btn photo-picker">Додати документ (PDF, Excel, Word)<input type="file" multiple name="files" accept=".pdf,.xlsx,.docx"></label><small data-docnames></small></div>';
}

function files(f) {
  return f.getAll('files').filter(x => x.name).map(x => x.name);
}

function finish() {
  throw Error('Використовуйте серверну операцію.');
}
export { attachForm, field, filesField, form, openModal, reviewForm, selectField, textField };
