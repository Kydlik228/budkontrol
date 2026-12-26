import { refresh } from '../layout/cabinet.js';
import { $ } from '../lib/format.js';
import { uiState } from '../state.js';
import { loginByTelegram } from './login.js';

function clearSession() {
  sessionStorage.removeItem('bkPreviousTest');
  sessionStorage.removeItem('bkSession');
  sessionStorage.removeItem('bkRole');
  location.reload();
}

const initData = typeof location === 'undefined' ? '' : new URLSearchParams(location.hash.slice(1)).get('tgWebAppData');

const inMini = !!initData;

async function startMini() {
  document.body.classList.add('in-mini');
  $('#login').hidden = true;
  const stamp = new URLSearchParams(initData).get('hash');
  if (!uiState.token || !stamp || sessionStorage.getItem('miniStamp') !== stamp) {
    uiState.token = null;
    for (const k of ['bkSession', 'bkRole', 'bkPreviousTest', 'miniStamp']) sessionStorage.removeItem(k);
    const user = JSON.parse(new URLSearchParams(initData).get('user') || '{}');
    sessionStorage.setItem('miniStamp', stamp);
    await loginByTelegram(initData, user.id);
    return;
  }
  await refresh(true);
}

export { clearSession, inMini, startMini };
