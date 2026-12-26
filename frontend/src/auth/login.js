import { api } from '../api/client.js';
import { refresh } from '../layout/cabinet.js';
import { $, esc } from '../lib/format.js';
import { uiState } from '../state.js';

// Кроки після логіна й пароля. Який саме потрібен, вирішує сервер.
const remember = '<label class="login-remember"><input type="checkbox" name="remember"> Запам’ятати цей пристрій на 30 днів</label>';

const codeInput = '<label for="loginCode">Код із застосунку</label><input required id="loginCode" name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="20">';

let deviceKey = '';

function setupBlock(setup) {
  return '<p>Відкрийте Google Authenticator, натисніть «+» і відскануйте QR-код.</p><div class="login-qr">' + setup.qr +
    '</div><p class="login-secret">Або введіть ключ вручну:<br><code>' + esc(setup.secret.match(/.{1,4}/g).join(' ')) + '</code></p>';
}

function recoveryBlock(codes) {
  return '<p>Збережіть резервні коди. Вони допоможуть увійти, якщо телефон загубиться. Кожен діє один раз, і більше ми їх не покажемо.</p><pre class="login-recovery">' +
    codes.map(esc).join('\n') + '</pre>';
}

const steps = {
  code: () => ({
    path: '/api/login/code',
    title: 'Підтвердження входу',
    body: '<p>Введіть 6 цифр із Google Authenticator або резервний код.</p>' + codeInput + remember,
    button: 'Підтвердити'
  }),
  password: () => ({
    path: '/api/login/password',
    title: 'Новий пароль',
    body: '<p>Замініть тимчасовий пароль на власний, від 10 символів.</p><label for="newPassword">Новий пароль</label><input required id="newPassword" name="password" type="password" autocomplete="new-password" minlength="10" maxlength="128"><label for="repeatPassword">Повторіть пароль</label><input required id="repeatPassword" name="repeat" type="password" autocomplete="new-password" maxlength="128">',
    button: 'Зберегти пароль'
  }),
  setup: result => ({
    path: '/api/login/setup',
    title: 'Захист входу',
    body: '<p>Для вашої ролі потрібен другий крок входу.</p>' + setupBlock(result.setup) + codeInput + remember,
    button: 'Увімкнути'
  })
};

function readDevice() {
  try {
    return localStorage.getItem(deviceKey) || '';
  } catch {
    return '';
  }
}

async function enter(token) {
  uiState.token = token;
  for (const key of ['bkRole', 'bkPreviousTest']) sessionStorage.removeItem(key);
  sessionStorage.setItem('bkSession', token);
  $('#login').reset();
  $('#loginStep').hidden = true;
  $('#login').hidden = false;
  await refresh(true);
}

function showStep(view, onSubmit) {
  $('#login').hidden = true;
  const form = $('#loginStep');
  form.hidden = false;
  form.innerHTML = '<h1>' + view.title + '</h1>' + view.body + '<button>' + view.button +
    '</button><p class="login-error" role="alert"></p>' + (view.final ? '' : '<button type="button" class="login-back">Увійти іншим акаунтом</button>');
  const back = form.querySelector('.login-back');
  if (back) back.onclick = () => location.reload();
  form.querySelector('input')?.focus();
  let sending = false;
  form.onsubmit = async event => {
    event.preventDefault();
    if (sending) return;
    sending = true;
    try {
      await onSubmit(new FormData(form));
    } catch (error) {
      const place = form.querySelector('.login-error');
      if (place) place.textContent = error.message;
    } finally {
      sending = false;
    }
  };
}

async function proceed(result) {
  if (result.device) try {
    localStorage.setItem(deviceKey, result.device);
  } catch {}
  if (result.recovery_codes) {
    showStep({
      title: 'Резервні коди',
      body: recoveryBlock(result.recovery_codes),
      button: 'Я зберіг коди, увійти',
      final: true
    }, () => enter(result.token));
    return;
  }
  if (result.token) return enter(result.token);
  const view = steps[result.step](result);
  showStep(view, async data => {
    if (data.has('repeat') && data.get('repeat') !== data.get('password')) throw Error('Паролі не збігаються.');
    const body = {
      ticket: result.ticket
    };
    if (data.has('password')) body.password = data.get('password');
    else Object.assign(body, {
      code: data.get('code'),
      remember: data.has('remember')
    });
    await proceed(await api(view.path, body));
  });
}

async function loginByPassword(login, password) {
  deviceKey = 'bkDevice:' + login.trim().toLowerCase();
  await proceed(await api('/api/login', {
    login,
    password,
    device: readDevice()
  }));
}

async function loginByTelegram(initData, uid) {
  deviceKey = 'bkDevice:tg' + uid;
  await proceed(await api('/api/mini', {
    initData,
    device: readDevice()
  }));
}

export { loginByPassword, loginByTelegram, recoveryBlock, setupBlock };
