import { receiptForm } from '../dialogs/receipts.js';
import { cancelRequestForm, detail, requestForm } from '../dialogs/requests.js';
import { actForm, correct1cForm, ptoEditForm, reportEditForm, transferForm } from '../dialogs/review.js';
import { go, render } from '../layout/render.js';
import { downloadBackupExcel, downloadBackupJson, exportCSV, exportLedger } from '../lib/exports.js';
import { $ } from '../lib/format.js';
import { available, hasRole, scoped } from '../lib/model.js';
import { fullPayments, saveInlinePayment } from '../pages/payments.js';
import { confirmPosting, postingDetail } from '../pages/posting.js';
import { staffCreateForm, staffForm, staffLoginForm } from '../pages/staff.js';
import { restoreRequest } from '../pages/trash.js';
import { uiState } from '../state.js';

// Кнопки кабінету: data-view відкриває сторінку, data-act виконує дію.
document.addEventListener('change', e => {
  const el = e.target,
    id = el.dataset?.full;
  if (!id) return;
  if (id === 'modal') {
    const input = $('#f-amount');
    input.disabled = el.checked;
    input.closest('.form-field').hidden = el.checked;
  } else {
    const input = $('#pay-' + id);
    input.hidden = input.disabled = el.checked;
    if (el.checked) fullPayments.add(Number(id));
    else fullPayments.delete(Number(id));
  }
});

document.addEventListener('click', e => {
  const layout = e.target.closest('button[data-layout]');
  if (layout) {
    uiState.requestLayout = layout.dataset.layout;
    try {
      localStorage.setItem('budkontrolRequestLayout', uiState.requestLayout);
    } catch {}
    render();
    return;
  }
  const mode = e.target.closest('button[data-posting-mode]');
  if (mode && uiState.currentUser) {
    uiState.postingMode = mode.dataset.postingMode;
    render();
    return;
  }
  const b = e.target.closest('button[data-view],button[data-act],button[data-open]');
  if (!uiState.currentUser) return;
  if (!b) {
    const card = uiState.role === 'foreman' && e.target.closest('[data-foreman-request]');
    if (card && !uiState.busy) {
      const r = scoped().find(r => r.id === Number(card.dataset.foremanRequest));
      if (r) {
        if ((uiState.role !== 'foreman' || r.own) && available(r) > 0) actForm('report', r);
        else detail(r);
      }
    }
    return;
  }
  if (b.dataset.view) {
    go(b.dataset.view);
    return;
  }
  if (b.dataset.open) {
    let r = scoped().find(r => r.id === Number(b.dataset.open));
    if (r) detail(r);
    return;
  }
  const a = b.dataset.act,
    r = scoped().find(r => r.id === Number(b.dataset.id));
  if (a === 'staffNew') staffCreateForm();
  else if (a === 'staffLogin') staffLoginForm(uiState.staff.find(p => p.id === Number(b.dataset.id)));
  else if (a === 'staff') staffForm(uiState.staff.find(p => p.id === Number(b.dataset.id)));
  else if (a === 'close') $('#dialog').close();
  else if (a === 'new' || a === 'newWorks') requestForm();
  else if (a === 'newReceipt') receiptForm(null, b.dataset.receiptType);
  else if (a === 'edit' && r) requestForm(r);
  else if (a === 'restoreRequest') restoreRequest(Number(b.dataset.id));
  else if (a === 'cancelRequest' && r) cancelRequestForm(r);
  else if (a === 'ptoEdit' && r) ptoEditForm(r);
  else if (a === 'editReport' && r) reportEditForm(r, b.dataset.report);
  else if (a === 'transferReport' && r) transferForm(r, b.dataset.report);
  else if (a === 'correct1c' && r) correct1cForm(r, b.dataset.report);
  else if (a === 'postingDetail' && r) postingDetail(r, b.dataset.report);
  else if (a === 'post1c' && r) confirmPosting(r, b.dataset.report);
  else if (a === 'inlinePay' && r) saveInlinePayment(r);
  else if (a === 'backupJson' && hasRole('manager')) downloadBackupJson();
  else if (a === 'backupExcel' && hasRole('manager')) downloadBackupExcel();
  else if (a === 'export') exportCSV();
  else if (a === 'exportLedger') exportLedger();
  else if (r) actForm(a, r, b.dataset.report);
});

document.addEventListener('input', e => {
  if (e.target.dataset?.pay) uiState.paymentDrafts[e.target.dataset.pay] = e.target.value;
});
