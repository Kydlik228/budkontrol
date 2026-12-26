import { acceptPhotos, startCamera } from './camera.js';
import { uiState } from './state.js';
import { $ } from './format.js';
import { fullPayments, saveInlinePayment } from './payments.js';
import { icons } from './navigation.js';
import { go, notify, render } from './render.js';
import { available, hasRole, scoped } from './model.js';
import { actForm, correct1cForm, ptoEditForm, reportEditForm, transferForm } from './review.js';
import { restoreRequest } from './trash.js';
import { cancelRequestForm, detail, requestForm } from './requests.js';
import { staffCreateForm, staffForm, staffLoginForm } from './staff.js';
import { clearReceiptPreviews, receiptForm, receiptPreviewUrls } from './receipts.js';
import { confirmPosting, postingDetail } from './posting.js';
import { downloadBackupExcel, downloadBackupJson, exportCSV, exportLedger, fileDownload } from './exports.js';
import { api, clearSession, inMini, openAdminChat, poll, startMini } from './session.js';
import { loginByPassword } from './login.js';
import { securityDialog } from './security.js';
import { documentBlob } from './api.js';
import { enablePhotoZoom } from './photos.js';
import { announceEdit, endEdit } from './presence.js';
document.addEventListener('click', e => {
  const button = e.target.closest?.('[data-camera]');
  if (button) startCamera(button.closest('[data-receipt-row],[data-photos]'));
});
document.addEventListener('change', e => {
  const input = e.target;
  if (input.matches?.('[data-photos] input[name="files"]')) input.closest('[data-photos]').querySelector('[data-docnames]').textContent = Array.from(input.files).map(f => f.name).join(', ');
  if (!input.matches?.('[data-native-camera],[data-gallery]')) return;
  const files = Array.from(input.files || []);
  acceptPhotos(input.closest('[data-receipt-row],[data-photos]'), files).finally(() => {
    input.value = '';
  });
});
try {
  const saved = localStorage.getItem('budkontrolNumberOrder');
  if (['asc', 'desc'].includes(saved)) uiState.numberOrder = saved;
} catch {}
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
icons.posting = icons.reported;
icons.closed = icons.registry;
try {
  uiState.requestLayout = localStorage.getItem('budkontrolRequestLayout') === 'list' ? 'list' : 'cards';
} catch {}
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
$('#menuToggle').addEventListener('click', () => $('.sidebar').classList.toggle('open'));
$('#dialog').addEventListener('click', e => {
  if (e.target === $('#dialog')) $('#dialog').close();
});
$('#dialog').addEventListener('close', clearReceiptPreviews);
document.addEventListener('click', openAdminChat);
$('#login').onsubmit = async e => {
  e.preventDefault();
  try {
    $('#error').textContent = '';
    await loginByPassword($('#loginName').value, $('#loginPassword').value);
  } catch (e) {
    $('#error').textContent = e.message;
  }
};
$('#security').onclick = () => securityDialog().catch(e => notify(e.message));
$('#logout').onclick = async () => {
  try {
    await api('/api/logout', {});
  } finally {
    if (inMini) {
      for (const k of ['bkSession', 'bkRole', 'bkPreviousTest', 'miniStamp']) sessionStorage.removeItem(k);
      location.replace('/');
      window.Telegram?.WebApp?.close();
    } else clearSession();
  }
};
if (inMini) startMini().catch(e => {
  $('#login').hidden = false;
  $('#error').textContent = e.message;
});
else poll();
setInterval(poll, 10000);
document.addEventListener('visibilitychange', poll);
document.addEventListener('click', async e => {
  const link = e.target.closest('a[href^="/api/file?"]');
  const local = e.target.closest('[data-previews] img,.receipt-file-state img');
  if (!link && !local) return;
  e.preventDefault();
  const viewer = document.createElement('dialog');
  viewer.className = 'photo-screen';
  viewer.setAttribute('aria-label', 'Перегляд фото');
  viewer.innerHTML = '<div class="photo-canvas"><p role="status">Завантаження…</p></div><button type="button" autofocus><span aria-hidden="true">×</span> Закрити</button>';
  const pane = viewer.querySelector('.photo-canvas');
  let objectUrl;
  viewer.querySelector('button').onclick = () => viewer.close();
  viewer.onclose = () => {
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    viewer.remove();
  };
  document.body.append(viewer);
  viewer.showModal();
  try {
    const blob = link ? await documentBlob(link.href) : null;
    if (!viewer.open) return;
    if (blob && !blob.type.startsWith('image/')) {
      viewer.close();
      fileDownload(blob, link.textContent.trim() || 'Документ');
      return;
    }
    const img = document.createElement('img');
    img.alt = 'Фото';
    img.onerror = () => {
      pane.textContent = 'Не вдалося відкрити фото.';
    };
    img.onload = () => {
      if (viewer.open) {
        pane.replaceChildren(img);
        enablePhotoZoom(pane, img);
      }
    };
    img.src = blob ? objectUrl = URL.createObjectURL(blob) : local.src;
  } catch (err) {
    if (viewer.open) pane.textContent = err.message;
  }
});
if (typeof MutationObserver !== 'undefined') new MutationObserver(() => {
  for (const img of document.querySelectorAll('img[data-private]')) {
    const path = img.dataset.private;
    delete img.dataset.private;
    documentBlob(path).then(blob => {
      if (!img.isConnected) return;
      img.src = URL.createObjectURL(blob);
      receiptPreviewUrls.add(img.src);
    }).catch(() => {
      img.alt = 'Фото недоступне';
    });
  }
}).observe(document.body, {
  childList: true,
  subtree: true
});
if (typeof window !== 'undefined') {
  window.addEventListener('pagehide', endEdit);
  $('#dialog').addEventListener('close', endEdit);
  document.addEventListener('click', e => {
    const btn = e.target.closest('button[data-act][data-id]');
    if (btn && ['edit', 'cancelRequest', 'ptoEdit', 'editReport', 'transferReport', 'correct1c', 'post1c', 'approve', 'return', 'report', 'acceptReport', 'rejectReport', 'refund', 'pay'].includes(btn.dataset.act) && $('#dialog').open) announceEdit('request', Number(btn.dataset.id), $('#dialog #actionForm'));
    if (uiState.editing && !uiState.editing.host.isConnected) endEdit();
  });
  document.addEventListener('focusin', e => {
    const form = e.target.closest('form[data-project-assign]');
    const id = Number(e.target.dataset.pay || e.target.dataset.full);
    if (form) announceEdit('project', form.dataset.projectAssign, form.parentElement);
    else if (id) announceEdit('request', id, e.target.closest('td'));
    else if (uiState.editing && !uiState.editing.host.closest('dialog') && !uiState.editing.host.contains(e.target)) endEdit();
  });
}
