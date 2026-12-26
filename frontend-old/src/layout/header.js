import { openModal } from '../components/forms.js';
import { $, esc, roles } from '../lib/format.js';
import { fullPayments } from '../pages/payments.js';
import { staffForm } from '../pages/staff.js';
import { uiState } from '../state.js';

// Адміністратор у робочому кабінеті: може перемикати ролі та відкривати тестові.
function canSwitchRoles() {
  return !!uiState.currentUser.office_admin && !uiState.training && uiState.role === 'administrator';
}

// Меню ролей, режим реєстру та контакти адміністраторів.
function renderHeader(x) {
  $('#problem').onclick = () => openModal('Сповістити про проблему', '<p>Оберіть адміністратора, щоб відкрити чат у Telegram.</p><div style="display:grid;gap:10px">' + ((x.contacts || []).map(c => {
    const handle = /^[a-zA-Z0-9_]{1,32}$/.test(c.username) ? c.username : '';
    const url = handle ? 'https://t.me/' + handle : 'tg://user?id=' + encodeURIComponent(c.id);
    return '<a data-admin-chat class="btn" style="text-decoration:none;padding:14px;justify-content:space-between" href="' +
      url +
      '">' +
      esc(c.name) +
      ' <span>' + (handle ? '@' + handle : 'Telegram') +
      ' ↗</span></a>';
  }).join('') || 'Немає доступних адміністраторів.') + '</div>');
  const picker = $('#role'),
    testPicker = $('#testRole'),
    admin = x.user.office_admin;
  const showRoles = canSwitchRoles();
  const enterAdmin = $('#enterAdmin');
  enterAdmin.style.display = admin && !showRoles ? 'flex' : 'none';
  enterAdmin.onclick = () => {
    if (admin) switchMode('administrator');
  };
  picker.hidden = picker.disabled = !admin;
  testPicker.hidden = testPicker.disabled = !showRoles;
  picker.innerHTML = admin ? (uiState.training ? '<option disabled value="training">Тест · ' + esc(roles[uiState.role]) + '</option>' : '') + (!uiState.training && uiState.role !== 'administrator' && uiState.role !== 'pto' ? '<option disabled value="working">' + esc(roles[uiState.role]) + '</option>' : '') +
    '<option value="officePto">ВТВ</option><option value="administrator">Адміністратор</option><option value="selfRole">Змінити мою роль…</option>' : '';
  testPicker.innerHTML = showRoles ? '<option value="">Тестова роль</option>' +
    Object.entries(roles).filter(([v]) => v !== 'administrator').map(([v, n]) => '<option value="' + v + '">Тест · ' + n + '</option>').join('') : '';
  function resetMenus() {
    picker.value = uiState.training ? 'training' : uiState.role === 'pto' ? 'officePto' : uiState.role === 'administrator' ? 'administrator' : 'working';
    testPicker.value = '';
  }
  resetMenus();
  function switchMode(next, editSelf = false) {
    if (uiState.busy || (fullPayments.size || [...document.querySelectorAll('[data-pay]')].some(el => el.value)) && !confirm('Незбережені суми буде втрачено. Змінити роль?')) {
      resetMenus();
      return;
    }
    if (uiState.training) sessionStorage.setItem('bkPreviousTest', uiState.role);
    if (editSelf) sessionStorage.setItem('bkOpenSelf', String(uiState.currentUser.tg_id));
    sessionStorage.setItem('bkRole', next);
    location.reload();
  }
  picker.onchange = () => {
    if (picker.value !== 'selfRole') return switchMode(picker.value);
    resetMenus();
    if (!showRoles) return switchMode('administrator', true);
    staffForm(uiState.staff.find(p => p.id === uiState.currentUser.tg_id));
  };
  testPicker.onchange = () => {
    if (testPicker.value) switchMode(testPicker.value);
  };
  const mode = $('#registerMode'),
    toggle = $('#switchRegister');
  mode.hidden = !showRoles && !(uiState.training && (admin || !x.user.training_only));
  mode.dataset.live = String(!uiState.training);
  $('#modeInfo').textContent = uiState.training ? 'Тестові заявки' : roles[uiState.role] + ' · Робочі дані';
  toggle.textContent = uiState.training ? 'Повернутися до роботи' : 'До тестових заявок';
  toggle.onclick = () => switchMode(uiState.training ? admin ? 'administrator' : '' : sessionStorage.getItem('bkPreviousTest') || 'foreman');
  $('#who').textContent = (x.user.tester ? '🟥 ТЕСТ · ' : '') + x.user.name + ' · ' + roles[uiState.role];
}

// Після перемикання на адміністратора відкриває зміну власної ролі, якщо її просили.
function openOwnRole() {
  if (!canSwitchRoles() || sessionStorage.getItem('bkOpenSelf') !== String(uiState.currentUser.tg_id)) return;
  sessionStorage.removeItem('bkOpenSelf');
  staffForm(uiState.staff.find(p => p.id === uiState.currentUser.tg_id));
}

function openAdminChat(e) {
  const link = e.target.closest?.('a[data-admin-chat]');
  const app = window.Telegram?.WebApp;
  if (link && link.href.startsWith('https://t.me/') && app?.openTelegramLink) {
    try {
      app.openTelegramLink(link.href);
      e.preventDefault();
    } catch {}
  }
}

export { openAdminChat, openOwnRole, renderHeader };
