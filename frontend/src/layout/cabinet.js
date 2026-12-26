import { api } from '../api/client.js';
import { $, people } from '../lib/format.js';
import { fullPayments } from '../pages/payments.js';
import { uiState } from '../state.js';
import { openOwnRole, renderHeader } from './header.js';
import { render } from './render.js';

// Завантажує дані кабінету й перемальовує сторінку, якщо вони змінилися.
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
    uiState.training = !!x.user.tester;
    document.body.classList.toggle('training', uiState.training);
    uiState.role = x.user.role;
    people[uiState.role] = x.user.name;
    uiState.currentUser = x.user;
    uiState.members = x.members || [];
    uiState.staff = x.staff || [];
    uiState.requests = x.requests;
    uiState.directory = x.directory;
    uiState.projectCatalog = x.projects;
    uiState.projects = x.projects.map(p => p.name);
    renderHeader(x);
    render();
    uiState.last = key;
    openOwnRole();
    $('#login').hidden = true;
    $('.shell').style.display = '';
  }
  $('#sync').textContent = 'Оновлено ' + new Date().toLocaleTimeString('uk-UA');
}

function poll() {
  if (uiState.token && !uiState.busy && !document.hidden) refresh().catch(() => {
    $('#sync').textContent = 'Зв’язок втрачено';
    $('#error').textContent = 'Сервер недоступний';
  });
}

export { poll, refresh };
