const els = {};
global.handlers = {};
global.document = {
  querySelectorAll() {
    return [];
  },
  querySelector(q) {
    return els[q] ??= {
      classList: {
        toggle() {},
        remove() {},
        add() {}
      },
      querySelectorAll() {
        return [];
      },
      close() {
        this.open = false;
      },
      showModal() {
        this.open = true;
      },
      style: {},
      addEventListener() {},
      dataset: {}
    };
  },
  body: {
    classList: {
      toggle() {},
      remove() {},
      add() {}
    },
    dataset: {}
  },
  addEventListener(k, f) {
    handlers[k] = f;
  }
};
global.sessionStorage = {
  getItem(k) {
    return k === 'bkRole' ? process.env.UI_ROLE : null;
  }
};
const orig = fetch;
global.fetch = (url, opt) => orig(process.argv[2] + url, opt);
require('../frontend-old/src/main.js');
const {
  uiState
} = require('../frontend-old/src/state.js');
const {
  refresh
} = require('../frontend-old/src/layout/cabinet.js');
const {
  $
} = require('../frontend-old/src/lib/format.js');
const {
  navItems
} = require('../frontend-old/src/layout/navigation.js');
const {
  render
} = require('../frontend-old/src/layout/render.js');
const {
  WORK_LIMIT,
  due,
  paid,
  scoped
} = require('../frontend-old/src/lib/model.js');
const {
  detail,
  requestForm
} = require('../frontend-old/src/dialogs/requests.js');
const {
  receiptForm
} = require('../frontend-old/src/dialogs/receipts.js');
const {
  paymentRows,
  saveInlinePayment
} = require('../frontend-old/src/pages/payments.js');
const {
  actForm
} = require('../frontend-old/src/dialogs/review.js');
const {
  backupSheets,
  snapshot
} = require('../frontend-old/src/lib/exports.js');
const {
  createXlsx
} = require('../frontend-old/src/lib/xlsx.js');

async function run() {
  for (const t of process.argv.slice(3)) {
    uiState.view = 'dashboard';
    uiState.last = '';
    uiState.token = t;
    await refresh(true);
    if (!process.env.V23 && !$('#content').innerHTML.includes('MiniWork')) throw Error('missing');
    for (const v of navItems()) {
      uiState.view = v;
      render();
    }
    for (const r of scoped()) detail(r);
    if (uiState.role === 'foreman') {
      requestForm();
      if (!$('#modal').innerHTML.includes('price1') || $('#modal').innerHTML.includes('price2') || !$('#addWork').onclick || WORK_LIMIT !== 15) throw Error('dynamic work rows');
      receiptForm(null, 'car');
      if (!$('#modal').innerHTML.includes('receiptRows')) throw Error('receipt gallery');
    }
    if (uiState.role === 'accountant') {
      const r = uiState.requests.find(x => x.stage === 'approved' && paid(x) > 0 && due(x) > 0);
      if (!r) throw Error('missing partial payment');
      if (!paymentRows([r]).includes('Сплатити всю суму')) throw Error('payment checkbox');
      const input = $('#pay-' + r.id);
      input.value = '1';
      handlers.change({
        target: {
          checked: true,
          dataset: {
            full: String(r.id)
          }
        }
      });
      if (!input.hidden || !input.disabled) throw Error('payment input visible');
      const original = global.fetch;
      let amount;
      global.fetch = async (path, options) => {
        amount = JSON.parse(options.body).amount;
        return new Response('{}', {
          status: 409
        });
      };
      await saveInlinePayment(r);
      if (amount !== due(r) || amount === r.amount) throw Error('wrong remainder');
      handlers.change({
        target: {
          checked: false,
          dataset: {
            full: String(r.id)
          }
        }
      });
      if (input.hidden || input.disabled) throw Error('payment input unavailable');
      await saveInlinePayment(r);
      if (amount !== 1) throw Error('partial payment');
      global.fetch = original;
      actForm('pay', r);
      if (!$('#modal').innerHTML.includes('Сплатити всю суму')) throw Error('modal checkbox');
      const field = {};
      $('#f-amount').closest = () => field;
      handlers.change({
        target: {
          checked: true,
          dataset: {
            full: 'modal'
          }
        }
      });
      if (!field.hidden || !$('#f-amount').disabled) throw Error('modal amount visible');
    }
    if (uiState.role === 'manager') createXlsx(backupSheets(snapshot()));
    console.log(uiState.role, uiState.requests.length);
    if (process.env.UI_ROLE === 'administrator') {
      if (uiState.role !== 'administrator' || !navItems().includes('teams')) throw Error('admin nav');
      uiState.view = 'teams';
      render();
      if (!$('#content').innerHTML.includes('Змінити доступ') || !$('#content').innerHTML.includes('Адміністратор')) throw Error('staff missing');
    }
  }
}
run().then(() => process.exit(0), e => {
  console.error(e);
  process.exit(1);
});
