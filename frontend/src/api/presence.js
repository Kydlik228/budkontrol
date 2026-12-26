import { uiState } from '../state.js';
import { requestHeaders } from './client.js';

// Only announce active editors. Viewing a request never marks it as being edited.
function announceEdit(kind, id, host) {
  if (!host || !id || !uiState.token) return;
  if (uiState.editing?.host === host && uiState.editing.id === id) return;
  endEdit();
  const banner = document.createElement('div');
  banner.className = 'notice';
  banner.hidden = true;
  banner.setAttribute('role', 'status');
  banner.style.cssText = 'background:#fff3cd;color:#794800;border:1px solid #e6bb55;padding:9px;border-radius:8px;white-space:normal';
  host.prepend(banner);
  const state = uiState.editing = {
    host,
    id,
    banner,
    data: {
      kind,
      id,
      tab: crypto.randomUUID()
    }
  };
  const check = async () => {
    if (uiState.editing !== state) return;
    if (!host.isConnected || host.closest('dialog:not([open])')) return endEdit();
    if (state.pending) return;
    state.pending = true;
    try {
      const res = await fetch('/api/editors', {
        method: 'POST',
        headers: requestHeaders(),
        body: JSON.stringify(state.data)
      });
      if (!res.ok) throw Error();
      const {
        names
      } = await res.json();
      if (state !== uiState.editing) return;
      banner.textContent = names.length ? '⚠️ Зараз ' + (names.length === 1 ? 'редагує' : 'редагують') + ': ' + names.join(', ') +
        '. Перед збереженням узгодьте зміни.' : '';
      banner.hidden = !names.length;
    } catch {
      banner.textContent = 'Не вдалося перевірити, хто ще редагує запис.';
      banner.hidden = false;
    } finally {
      state.pending = false;
    }
  };
  state.timer = setInterval(check, 5000);
  check();
}

function endEdit() {
  const old = uiState.editing;
  if (!old) return;
  uiState.editing = null;
  clearInterval(old.timer);
  old.banner.remove();
  fetch('/api/editors', {
    method: 'POST',
    headers: requestHeaders(),
    body: JSON.stringify({
      ...old.data,
      leave: true
    }),
    keepalive: true
  }).catch(() => {});
}

export { announceEdit, endEdit };
