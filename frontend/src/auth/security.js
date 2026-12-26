import { api } from '../api/client.js';
import { attachForm, field, form, openModal } from '../components/forms.js';
import { notify } from '../components/notify.js';
import { $, esc } from '../lib/format.js';
import { uiState } from '../state.js';
import { recoveryBlock, setupBlock } from './login.js';

const codeField = (label = 'Код із застосунку') => field(label, 'code', 'text', '', 'required inputmode="numeric" autocomplete="one-time-code" maxlength="20"');

function keepSession(result) {
  uiState.token = result.token;
  sessionStorage.setItem('bkSession', result.token);
}

async function securityDialog() {
  const info = await api('/api/account/security');
  openModal('Безпека входу', '<div class="security-block"><h3>Пароль</h3>' +
    (info.login ? '<p>Логін: <b>' + esc(info.login) + '</b></p><button type="button" class="btn" id="changePassword">Змінити пароль</button>' :
      '<p>Логін для сайту видає адміністратор.</p>') +
    '</div><div class="security-block"><h3>Google Authenticator</h3><p>' +
    (info.two_factor ? 'Увімкнено: під час входу потрібен код із телефона.' : 'Вимкнено. Код із телефона захистить акаунт, навіть якщо хтось дізнається пароль.') +
    '</p><button type="button" class="btn" id="setupTwoFactor">' + (info.two_factor ? 'Підключити інший телефон' : 'Увімкнути') + '</button>' +
    (info.two_factor && !info.two_factor_required ? ' <button type="button" class="btn" id="disableTwoFactor">Вимкнути</button>' : '') + '</div>');
  if (info.login) $('#changePassword').onclick = passwordForm;
  $('#setupTwoFactor').onclick = () => info.two_factor ? confirmPhone() : startSetup('');
  if ($('#disableTwoFactor')) $('#disableTwoFactor').onclick = disableForm;
}

function passwordForm() {
  openModal('Змінити пароль', form(field('Поточний пароль', 'current', 'password', '', 'required autocomplete="current-password" maxlength="128"') +
    field('Новий пароль, від 10 символів', 'password', 'password', '', 'required autocomplete="new-password" minlength="10" maxlength="128"') +
    field('Повторіть новий пароль', 'repeat', 'password', '', 'required autocomplete="new-password" maxlength="128"') +
    '<p>На інших пристроях доведеться увійти ще раз.</p>', 'Зберегти'));
  attachForm(async data => {
    if (data.get('password') !== data.get('repeat')) throw Error('Паролі не збігаються.');
    keepSession(await api('/api/account/password', {
      current: data.get('current'),
      password: data.get('password')
    }));
    $('#dialog').close();
    notify('Пароль змінено');
  });
}

function confirmPhone() {
  openModal('Підключити інший телефон', form('<p>Підтвердьте, що це ви.</p>' + codeField('Код зі старого телефона або резервний код'), 'Далі'));
  attachForm(data => startSetup(data.get('code')));
}

async function startSetup(code) {
  let result;
  try {
    result = await api('/api/account/two-factor/setup', {
      code
    });
  } catch (error) {
    if ($('#formError')) throw error;
    return notify(error.message);
  }
  openModal('Підключення Google Authenticator', form(setupBlock(result.setup) + codeField(), 'Увімкнути'));
  attachForm(async data => {
    const enabled = await api('/api/account/two-factor/enable', {
      code: data.get('code')
    });
    keepSession(enabled);
    openModal('Резервні коди', recoveryBlock(enabled.recovery_codes) + '<button class="btn primary" data-act="close">Я зберіг коди</button>');
  });
}

function disableForm() {
  openModal('Вимкнути Google Authenticator', form(codeField('Код із застосунку або резервний код'), 'Вимкнути'));
  attachForm(async data => {
    await api('/api/account/two-factor/disable', {
      code: data.get('code')
    });
    $('#dialog').close();
    notify('Код під час входу вимкнено');
  });
}

export { securityDialog };
