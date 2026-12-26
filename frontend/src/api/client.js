import { clearSession } from '../auth/session.js';
import { uiState } from '../state.js';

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

function requestHeaders() {
  return {
    'X-Web-Session': uiState.token || '',
    'X-Test-Role': sessionStorage.getItem('bkRole') || ''
  };
}

async function documentBlob(url) {
  const response = await fetch(url, {
    headers: requestHeaders(),
    cache: 'no-store'
  });
  if (!response.ok) throw Error('Файл недоступний');
  return response.blob();
}

export { api, documentBlob, requestHeaders };
