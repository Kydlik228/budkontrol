import { send } from '../api/actions.js';
import { api } from '../api/client.js';
import { attachForm, field, form, openModal } from '../components/forms.js';
import { notify } from '../components/notify.js';
import { refresh } from '../layout/cabinet.js';
import { heading } from '../layout/navigation.js';
import { $, esc, roles } from '../lib/format.js';
import { ENGINEERS } from '../lib/model.js';
import { uiState } from '../state.js';

const staffRoles = {
  ...roles,
  pending: 'Очікує погодження',
  blocked: 'Заблоковано'
};

function teamPage() {
  return heading('Працівники', 'Доступ до робочої системи') + '<p><button class="btn primary" data-act="staffNew">＋ Додати працівника</button></p><section class="panel staff-list">' +
    uiState.staff.map(p => '<div class="staff-row"><div><strong>' + esc(p.name) + '</strong><div class="muted">' + (p.telegram ? 'Telegram ID ' + p.id : 'Без Telegram') + ' · ' +
    (p.login ? 'Логін: ' + esc(p.login) : 'Логіна ще немає') + (p.two_factor ? ' · Код увімкнено' : '') +
    '</div></div><div>' + (p.admin ? '<b>Адміністратор</b> · ' : '') +
    esc(staffRoles[p.role] || 'Тестовий кабінет') + (p.role === 'foreman' ? ' · ' + esc(p.engineer) : '') + (p.requested ? ' · Запит: ' + esc(staffRoles[p.requested] || p.requested) : '') +
    '</div>' + (p.locked ? '<small>Захищено</small>' : '<div class="staff-actions"><button class="btn mini" data-act="staff" data-id="' + p.id + '">' + (p.role === 'pending' ? 'Розглянути' : 'Змінити доступ') +
    '</button>' + (p.id === uiState.currentUser.tg_id ? '' : ' <button class="btn mini" data-act="staffLogin" data-id="' + p.id + '">Логін і пароль</button>') + '</div>') +
    '</div>').join('') +
    '</section>';
}

function staffForm(p) {
  if (!p || p.locked || uiState.role !== 'administrator') return;
  const choices = {
    keep: 'Залишити поточну роль',
    manager: roles.manager,
    engineerS: roles.engineerS,
    engineerO: roles.engineerO,
    pto: roles.pto,
    accountant: roles.accountant,
    foreman: roles.foreman,
    blocked: 'Заблокувати доступ'
  };
  const own = p.id === uiState.currentUser.tg_id;
  if (own) delete choices.blocked;
  openModal(own ? 'Моя робоча роль' : 'Змінити доступ', form('<p>' + (p.telegram ? 'Telegram ID ' + p.id : 'Без Telegram') + ' · ' + esc(staffRoles[p.role] || 'Тестовий кабінет') + '</p>' +
    field('ПІБ працівника', 'staffName', 'text', p.name, 'required maxlength="100"') +
    '<div class="form-field"><label for="staffRole">Робоча роль</label><select required name="next" id="staffRole">' +
    Object.entries(choices).map(([v, n]) => '<option value="' + v + '">' + n + '</option>').join('') +
    '</select></div><div id="engineerField" class="form-field" style="display:none"><label for="staffEngineer">Головний інженер</label><select disabled required name="engineer" id="staffEngineer"><option value="">Оберіть інженера</option>' +
    engineerOptions(p.engineer) +
    '</select></div><p>' + (own ? 'Після зміни ролі відкриється вибраний кабінет. Повернутися можна кнопкою «Перейти до адміністратора».' : 'Повторний вхід потрібен лише після зміни ролі чи команди.') +
    '</p>', 'Застосувати'));
  watchRole();
  attachForm(f => {
    const v = f.get('next'),
      engineer = f.get('engineer') || '';
    if (v === 'foreman' && !ENGINEERS.includes(engineer)) throw Error('Оберіть головного інженера');
    const newName = String(f.get('staffName') || '').trim().replace(/\s+/g, ' ');
    if (!newName) throw Error('Введіть ПІБ працівника.');
    if (v === 'keep' && newName === p.name) throw Error('Змініть ПІБ або виберіть роль.');
    if (!choices[v] || !confirm((p.name === newName ? p.name : p.name + ' → ' + newName) + ' · ' + choices[v] + (engineer ? ' · Головний інженер: ' + engineer : '') +
      '?')) return;
    send({
      action: 'staff',
      id: p.id,
      oldName: p.name,
      newName,
      oldRole: p.role,
      oldEngineer: p.engineer,
      newRole: v,
      engineer
    });
  });
}

function engineerOptions(selected = '') {
  return ENGINEERS.map(n => '<option ' + (selected === n ? 'selected' : '') + '>' + esc(n) + '</option>').join('');
}

// Головного інженера обирають лише для виконроба.
function watchRole() {
  $('#staffRole').onchange = () => {
    const show = $('#staffRole').value === 'foreman';
    $('#engineerField').style.display = show ? '' : 'none';
    $('#staffEngineer').disabled = !show;
  };
}

const loginField = (value = '') => field('Логін', 'login', 'text', value, 'required minlength="3" maxlength="64" autocapitalize="none" autocomplete="off" spellcheck="false" placeholder="ivan.petrenko"');

function showPassword(result) {
  openModal('Передайте працівнику', '<p>Логін: <b>' + esc(result.login) + '</b></p><p>Тимчасовий пароль: <code class="one-time-password">' + esc(result.password) +
    '</code></p><p>Пароль показано лише зараз. Під час першого входу працівник замінить його на власний.</p><button class="btn primary" data-act="close">Готово</button>');
  $('#dialog').addEventListener('close', () => refresh(true).catch(() => {}), {
    once: true
  });
}

function staffCreateForm() {
  if (uiState.role !== 'administrator') return;
  const choices = ['foreman', 'pto', 'accountant', 'manager', 'engineerS', 'engineerO'];
  openModal('Новий працівник', form(field('ПІБ', 'staffName', 'text', '', 'required maxlength="100"') +
    '<div class="form-field"><label for="staffRole">Роль</label><select required name="role" id="staffRole"><option value="">Оберіть роль</option>' +
    choices.map(v => '<option value="' + v + '">' + esc(roles[v]) + '</option>').join('') +
    '</select></div><div id="engineerField" class="form-field" style="display:none"><label for="staffEngineer">Головний інженер</label><select disabled required name="engineer" id="staffEngineer"><option value="">Оберіть інженера</option>' +
    engineerOptions() + '</select></div>' + loginField() +
    field('Telegram ID (необов’язково)', 'telegram', 'text', '', 'inputmode="numeric" pattern="[0-9]{1,15}"') +
    '<p>Telegram ID потрібен для сповіщень і входу з Telegram. Додати його пізніше не можна.</p>', 'Створити'));
  watchRole();
  attachForm(async f => {
    showPassword(await api('/api/staff', {
      name: f.get('staffName'),
      role: f.get('role'),
      engineer: f.get('engineer') || '',
      login: f.get('login'),
      tg_id: f.get('telegram') ? Number(f.get('telegram')) : null
    }));
  });
}

function staffLoginForm(p) {
  if (!p || p.locked || uiState.role !== 'administrator') return;
  openModal('Логін і пароль', form('<p><b>' + esc(p.name) + '</b></p>' + loginField(p.login) +
    '<p>Буде створено новий тимчасовий пароль. Працівнику доведеться увійти ще раз.</p>' +
    (p.two_factor ? '<p><button type="button" class="btn" id="resetTwoFactor">Скинути Google Authenticator</button><br><small>Якщо працівник втратив телефон.</small></p>' : ''),
    p.login ? 'Скинути пароль' : 'Видати пароль'));
  if (p.two_factor) $('#resetTwoFactor').onclick = async () => {
    if (!confirm('Скинути Google Authenticator для ' + p.name + '?')) return;
    try {
      await api('/api/staff/' + p.id + '/two-factor/reset', {});
      $('#dialog').close();
      notify('Скинуто. Працівник підключить новий телефон.');
      uiState.last = '';
      refresh().catch(() => {});
    } catch (error) {
      $('#formError').textContent = error.message;
    }
  };
  attachForm(async f => showPassword(await api('/api/staff/' + p.id + '/login', {
    login: f.get('login')
  })));
}

export { staffCreateForm, staffForm, staffLoginForm, teamPage };
