import { perform } from '../api/actions.js';
import { heading } from '../layout/navigation.js';
import { $, esc, money } from '../lib/format.js';
import { ENGINEERS, activeEngineer, paid, scoped, sum, teamClass, teamLabel } from '../lib/model.js';
import { uiState } from '../state.js';

function projectTeamOptions(value = '') {
  return '<option value="" disabled ' + (!value ? 'selected' : '') + '>Оберіть інженера</option>' +
    [...ENGINEERS, 'Обидва'].map(e => '<option value="' + esc(e) + '" ' + (e === value ? 'selected' : '') + '>' + esc(teamLabel(e)) + '</option>').join('');
}

function projectsPage() {
  const own = activeEngineer(),
    manage = ['administrator', 'manager', 'pto'].includes(uiState.role);
  const groups = (own ? [own, 'Обидва'] : ['Саша', 'Олег', 'Обидва', '']).map(e => ({
    e,
    items: uiState.projectCatalog.filter(p => (p.engineer || '') === e)
  }));
  return heading('Об’єкти будівництва', 'Об’єкти доступні виконробам лише їхньої команди.') +
    '<section class="panel project-add-panel"><h2>Додати об’єкт</h2><form id="addProjectForm" class="project-add"><label for="projectName">Назва об’єкта<input id="projectName" name="name" required maxlength="160" placeholder="Наприклад, реконструкція ліцею"></label>' + (own ? '<label>Головний інженер<input value="' + esc(teamLabel(own)) + '" disabled></label>' : '<label>Головний інженер<select name="engineer" required>' + projectTeamOptions() + '</select></label>') +
    '<button class="btn primary" type="submit">Додати об’єкт</button></form></section>' + groups.map(({
    e,
    items
  }) => '<section class="panel table-panel project-team-section"><div class="engineer-heading ' + teamClass(e) +
    '"><h2>' +
    esc(e ? teamLabel(e) : 'Без інженера') +
    '</h2><span>' +
    items.length +
    ' об’єктів</span></div>' + (!e && items.length ? '<p class="notice project-assignment-note">Призначте інженера наявним об’єктам, щоб виконроби могли подавати нові заявки.</p>' : '') + (items.length ? '<div class="project-grid">' + items.map(p => {
    const a = scoped().filter(r => r.project === p.name);
    return '<article class="project-card"><div><h3>' + esc(p.name) +
      '</h3><div class="project-stat"><span>Заявок: <b>' +
      a.length +
      '</b></span><span>Видано: <b>' +
      money(sum(a.map(paid))) +
      '</b></span></div>' + (manage ? '<form class="project-assign" data-project-assign="' + esc(p.name) +
      '"><label>Команда<select name="engineer" required>' +
      projectTeamOptions(p.engineer || '') +
      '</select></label><button class="btn mini" type="submit">Зберегти</button></form>' : '') +
      '</div></article>';
  }).join('') + '</div>' : '<div class="empty">Немає об’єктів.</div>') + '</section>').join('');
}

function setupProjectForm() {
  if (uiState.view !== 'projects') return;
  const f = $('#addProjectForm');
  if (f) f.addEventListener('submit', e => {
    e.preventDefault();
    const fd = new FormData(f);
    perform('/api/project', {
      name: fd.get('name'),
      engineer: activeEngineer() || fd.get('engineer')
    }, null, 'Об’єкт додано.');
  });
  document.querySelectorAll('form[data-project-assign]').forEach(form => form.addEventListener('submit', e => {
    e.preventDefault();
    const fd = new FormData(form);
    perform('/api/project', {
      action: 'assign',
      name: form.dataset.projectAssign,
      previous: uiState.projectCatalog.find(p => p.name === form.dataset.projectAssign)?.engineer,
      engineer: fd.get('engineer')
    }, null, 'Команду об’єкта збережено.');
  }));
}

export { projectsPage, setupProjectForm };
