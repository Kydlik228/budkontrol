import { $ } from '../lib/format.js';
import { uiState } from '../state.js';

function notify(message) {
  $('#toast').textContent = message;
  $('#toast').classList.add('show');
  clearTimeout(uiState.toastTimer);
  uiState.toastTimer = setTimeout(() => $('#toast').classList.remove('show'), 3500);
}

export { notify };
