import './events/photos.js';
import './events/actions.js';
import './events/editing.js';
import { api } from './api/client.js';
import { loginByPassword } from './auth/login.js';
import { securityDialog } from './auth/security.js';
import { clearSession, inMini, startMini } from './auth/session.js';
import { notify } from './components/notify.js';
import { clearReceiptPreviews } from './dialogs/receipts.js';
import { poll } from './layout/cabinet.js';
import { openAdminChat } from './layout/header.js';
import { $ } from './lib/format.js';
import { uiState } from './state.js';

// Точка входу: налаштування з браузера, постійні кнопки, вхід та оновлення даних.
try {
  const saved = localStorage.getItem('budkontrolNumberOrder');
  if (['asc', 'desc'].includes(saved)) uiState.numberOrder = saved;
} catch {}

try {
  uiState.requestLayout = localStorage.getItem('budkontrolRequestLayout') === 'list' ? 'list' : 'cards';
} catch {}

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
