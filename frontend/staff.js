import { $, esc, roles } from './format.js';
import { heading } from './navigation.js';
import { uiState } from './state.js';
import { attachForm, field, form, openModal } from './forms.js';
import { ENGINEERS } from './model.js';
import { send } from './session.js';
const staffRoles = {
  ...roles,
  pending: 'Очікує погодження',
  blocked: 'Заблоковано'
};

function teamPage() {
  return heading('Працівники', 'Доступ до робочої системи') + '<section class="panel staff-list">' +
    uiState.staff.map(p => '<div class="staff-row"><div><strong>' + esc(p.name) + '</strong><div class="muted">Telegram ID ' + p.id +
    '</div></div><div>' + (p.admin ? '<b>Адміністратор</b> · ' : '') +
    esc(staffRoles[p.role] || 'Тестовий кабінет') + (p.role === 'foreman' ? ' · ' + esc(p.engineer) : '') + (p.requested ? ' · Запит: ' + esc(staffRoles[p.requested] || p.requested) : '') +
    '</div>' + (p.locked ? '<small>Захищено</small>' : '<button class="btn mini" data-act="staff" data-id="' + p.id + '">' + (p.role === 'pending' ? 'Розглянути' : 'Змінити доступ') +
    '</button>') +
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
  openModal(own ? 'Моя робоча роль' : 'Змінити доступ', form('<p>Telegram ID ' + p.id + ' · ' + esc(staffRoles[p.role] || 'Тестовий кабінет') + '</p>' +
    field('ПІБ працівника', 'staffName', 'text', p.name, 'required maxlength="100"') +
    '<div class="form-field"><label for="staffRole">Робоча роль</label><select required name="next" id="staffRole">' +
    Object.entries(choices).map(([v, n]) => '<option value="' + v + '">' + n + '</option>').join('') +
    '</select></div><div id="engineerField" class="form-field" style="display:none"><label for="staffEngineer">Головний інженер</label><select disabled required name="engineer" id="staffEngineer"><option value="">Оберіть інженера</option>' +
    ENGINEERS.map(n => '<option ' + (p.engineer === n ? 'selected' : '') + '>' + esc(n) + '</option>').join('') +
    '</select></div><p>' + (own ? 'Після зміни ролі відкриється вибраний кабінет. Повернення до адміністратора через /admin res.' : 'Повторний вхід потрібен лише після зміни ролі чи команди.') +
    '</p>', 'Застосувати'));
  $('#staffRole').onchange = () => {
    const show = $('#staffRole').value === 'foreman';
    $('#engineerField').style.display = show ? '' : 'none';
    $('#staffEngineer').disabled = !show;
  };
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
export { staffForm, teamPage };
