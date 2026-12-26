import { perform } from '../api/actions.js';
import { esc, money } from '../lib/format.js';
import { hasRole, requestNo, requestPayload } from '../lib/model.js';
import { uiState } from '../state.js';

const clock = new Intl.DateTimeFormat('uk-UA', {
  timeZone: 'Europe/Kyiv', dateStyle: 'short', timeStyle: 'short'
});

function trashItems() {
  return uiState.requests.filter(r => r.stage === 'cancelled' && r.restoreUntil &&
    (hasRole('pto') || (uiState.role === 'foreman' && r.own && r.cancelledByRole === 'foreman')))
    .sort((a, b) => Date.parse(b.cancelledAt) - Date.parse(a.cancelledAt));
}

function trashPage() {
  const items = trashItems();
  return '<h1>Кошик</h1><p class="sub">На відновлення є 7 діб від видалення. Час київський.</p>' +
    (items.length ? items.map(r => `
      <section class="panel">
        <h2>№${esc(requestNo(r))} · ${esc(r.project)}</h2>
        <p>${esc(r.person)} · <b>${money(r.amount)}</b></p>
        <p class="sub">Видалено ${clock.format(new Date(r.cancelledAt))} · ${esc(r.cancelledBy)}</p>
        <p>Відновити до <b>${clock.format(new Date(r.restoreUntil))}</b></p>
        <button class="btn primary" data-act="restoreRequest" data-id="${r.id}">Відновити заявку</button>
      </section>`).join('') : '<div class="empty">Немає заявок, які можна відновити.</div>');
}

function restoreRequest(id) {
  const r = trashItems().find(item => item.id === id);
  if (r) return perform('/api/operation', requestPayload('restoreRequest', r), null, 'Заявку відновлено.', true);
}

export { restoreRequest, trashItems, trashPage };
