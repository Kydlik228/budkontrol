import { uiState } from './state.js';
import { fullPayments } from './payments.js';
import { $, esc, people, roles } from './format.js';
import { openModal } from './forms.js';
import { staffForm } from './staff.js';
import { notify, render } from './render.js';

function clearSession() {
  sessionStorage.removeItem('bkPreviousTest');
  sessionStorage.removeItem('bkSession');
  sessionStorage.removeItem('bkRole');
  location.reload();
}

async function api(url, data) {
  const res = await fetch(url, {
    method: data ? 'POST' : 'GET',
    cache: 'no-store',
    headers: {
      'X-Web-Session': uiState.token || '',
      'X-Test-Role': sessionStorage.getItem('bkRole') || '',
      'Content-Type': 'application/json'
    },
    body: JSON.stringify(data)
  });
  if (res.status === 403 && url === '/api/office' && sessionStorage.getItem('bkRole')) {
    clearSession();
    throw Error('Тестовий доступ завершено');
  }
  if (res.status === 401 && uiState.token) {
    clearSession();
    throw Error('Сесія завершена');
  }
  const obj = await res.json();
  if (!res.ok) throw Object.assign(Error(obj.error || 'Помилка сервера'), {
    status: res.status
  });
  return obj;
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

async function refresh(force = false) {
  const n = ++uiState.seq,
    x = await api('/api/office');
  if (uiState.seq !== n) return;
  const key = JSON.stringify([x.user, x.requests, x.projects, x.directory, x.staff, x.members, x.contacts]);
  if (uiState.last && uiState.role !== x.user.role) {
    location.reload();
    return;
  }
  if (!force && (uiState.busy || uiState.editing || fullPayments.size || $('#dialog').open || document.activeElement.matches('input,textarea,select') || Array.from(document.querySelectorAll('[data-pay]')).some(el => el.value))) return;
  if (force || uiState.last !== key) {
    if (uiState.last && uiState.role !== x.user.role) {
      location.reload();
      return;
    }
    uiState.training = !!x.user.tester;
    document.body.classList.toggle('training', uiState.training);
    uiState.role = x.user.role;
    people[uiState.role] = x.user.name;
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
    uiState.currentUser = x.user;
    uiState.members = x.members || [];
    uiState.staff = x.staff || [];
    uiState.requests = x.requests;
    uiState.directory = x.directory;
    uiState.projectCatalog = x.projects;
    uiState.projects = x.projects.map(p => p.name);
    const picker = $('#role'),
      testPicker = $('#testRole'),
      admin = x.user.office_admin;
    const showRoles = !!admin && !uiState.training && uiState.role === 'administrator';
    const enterAdmin = $('#enterAdmin');
    enterAdmin.style.display = admin && !showRoles ? 'flex' : 'none';
    enterAdmin.onclick = () => {
      if (admin) switchMode('administrator');
    };
    picker.hidden = picker.disabled = !admin;
    testPicker.hidden = testPicker.disabled = !showRoles;
    picker.innerHTML = admin ? (uiState.training ? '<option disabled value="training">Тест · ' + esc(roles[uiState.role]) + '</option>' : '') + (!uiState.training && uiState.role !== 'administrator' && uiState.role !== 'pto' ? '<option disabled value="working">' + esc(roles[uiState.role]) + '</option>' : '') +
      '<option value="officePto">ПТО</option><option value="administrator">Адміністратор</option><option value="selfRole">Змінити мою роль…</option>' : '';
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
    render();
    uiState.last = key;
    if (showRoles && sessionStorage.getItem('bkOpenSelf') === String(uiState.currentUser.tg_id)) {
      sessionStorage.removeItem('bkOpenSelf');
      staffForm(uiState.staff.find(p => p.id === uiState.currentUser.tg_id));
    }
    $('#login').hidden = true;
    $('.shell').style.display = '';
  }
  $('#sync').textContent = 'Оновлено ' + new Date().toLocaleTimeString('uk-UA');
}

async function send(body, url = '/api/action') {
  if (uiState.busy) return;
  uiState.busy = true;
  uiState.seq++;
  try {
    const result = await api(url, body);
    if (body.action === 'staff' && body.newRole !== 'keep' && body.id === uiState.currentUser.tg_id) {
      sessionStorage.removeItem('bkRole');
      location.reload();
      return;
    }
    $('#dialog').close();
    uiState.paymentDrafts = {};
    uiState.last = '';
    try {
      await refresh(true);
      notify(result.id ? 'Заявка №' + result.id + ' збережена' : 'Збережено');
    } catch {
      notify('Збережено. Оновіть сторінку.');
    }
  } catch (e) {
    if ($('#dialog').open && $('#formError')) $('#formError').textContent = e.message;
    else notify(e.message);
  } finally {
    uiState.busy = false;
  }
}

function poll() {
  if (uiState.token && !uiState.busy && !document.hidden) refresh().catch(() => {
    $('#sync').textContent = 'Зв’язок втрачено';
    $('#error').textContent = 'Сервер недоступний';
  });
}
const initData = typeof location === 'undefined' ? '' : new URLSearchParams(location.hash.slice(1)).get('tgWebAppData');
const inMini = !!initData;

function fillBrowserLogin() {
  if (typeof location === 'undefined' || !location.hash.startsWith('#login=')) return false;
  const code = location.hash.slice(7);
  history.replaceState(null, '', location.pathname + location.search);
  if (!/^[a-f0-9]{16}$/.test(code)) return false;
  uiState.token = null;
  $('#code').value = code;
  $('#login').hidden = false;
  return true;
}

async function startMini() {
  document.body.classList.add('in-mini');
  $('#login').hidden = true;
  const stamp = new URLSearchParams(initData).get('hash');
  if (!uiState.token || !stamp || sessionStorage.getItem('miniStamp') !== stamp) {
    uiState.token = null;
    for (const k of ['bkSession', 'bkRole', 'bkPreviousTest', 'miniStamp']) sessionStorage.removeItem(k);
    const x = await api('/api/mini', {
      initData
    });
    uiState.token = x.token;
    sessionStorage.setItem('bkSession', uiState.token);
    sessionStorage.setItem('miniStamp', stamp);
  }
  await refresh(true);
}
export {
  api,
  clearSession,
  fillBrowserLogin,
  inMini,
  openAdminChat,
  poll,
  refresh,
  send,
  startMini
};
