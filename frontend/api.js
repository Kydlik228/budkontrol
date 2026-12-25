import { uiState } from './state.js';
import { scoped, sum } from './model.js';
import { api, refresh } from './session.js';
import { endEdit } from './presence.js';
import { $ } from './format.js';
import { detail } from './requests.js';
import { notify } from './render.js';

function requestHeaders() {
  return {
    'X-Web-Session': uiState.token || '',
    'X-Test-Role': sessionStorage.getItem('bkRole') || ''
  };
}

async function perform(path, p, fd, message, open = false) {
  if (uiState.busy) return;
  uiState.busy = true;
  uiState.seq++;
  try {
    const files = fd?.getAll('files').filter(f => f.size && f.name) || [];
    if (files.length > 15 || files.some(f => f.size > 8000000) || sum(files.map(f => f.size)) > 30000000) throw Error('До 15 файлів, 8 МБ кожен і 30 МБ разом.');
    p._uploads = await Promise.all(files.map(f => new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve({
        name: f.name,
        data: reader.result.split(',')[1]
      });
      reader.onerror = () => reject(Error('Не вдалося прочитати файл'));
      reader.readAsDataURL(f);
    })));
    const result = await api(path, p);
    endEdit();
    $('#dialog').close();
    uiState.last = '';
    delete uiState.paymentDrafts[p.id];
    try {
      await refresh(true);
      if (open && result.id) {
        const r = scoped().find(r => r.id === result.id);
        if (r) detail(r);
      }
      notify(message);
    } catch {
      notify('Збережено. Оновіть сторінку.');
    }
    return result;
  } catch (e) {
    if (e.status === 409) {
      $('#dialog').close();
      await refresh(true).catch(() => {});
    }
    if ($('#formError')) $('#formError').textContent = e.message;
    notify(e.message);
  } finally {
    uiState.busy = false;
  }
}

async function documentBlob(url) {
  const response = await fetch(url, {
    headers: requestHeaders(),
    cache: 'no-store'
  });
  if (!response.ok) throw Error('Файл недоступний');
  return response.blob();
}
export { documentBlob, perform, requestHeaders };
