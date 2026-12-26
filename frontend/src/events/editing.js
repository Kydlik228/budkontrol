import { announceEdit, endEdit } from '../api/presence.js';
import { $ } from '../lib/format.js';
import { uiState } from '../state.js';

// Повідомляє іншим, що запис зараз редагують.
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
