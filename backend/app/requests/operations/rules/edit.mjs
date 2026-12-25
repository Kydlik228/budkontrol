import {
  RECEIPT_TYPES,
  actorName,
  amount,
  cents,
  date,
  fail,
  money,
  now,
  receiptLabel,
  str,
  total
} from './validation.mjs';
import { checkWorks } from './fields.mjs';
import { audit, correction } from './balances.mjs';

async function editPtoRequest(env, u, r, p) {
  if (!['administrator', 'pto'].includes(u.role)) fail(403, 'Редагування доступне тільки ПТО.');
  const reason = str(p.reason, 2000, true),
    before = {
      project: r.project,
      person: r.person,
      executor: r.executor,
      created: r.created,
      due: r.due,
      title: r.title,
      amount: r.amount,
      approved: r.approved,
      description: r.description,
      workItems: r.workItems,
      receipts: r.receipts,
      receiptType: r.receiptType,
      note: r.note
    };
  const project = str(p.project, 160, true);
  if (project !== r.project && !env.projects.some(x => x.name === project)) fail(400, 'Оберіть існуючий об’єкт.');
  r.project = project;
  r.executor = str(p.executor, 100);
  r.created = p.created && p.created !== String(r.created || '').slice(0, 10) ? date(p.created) : r.created;
  r.due = p.due ? date(p.due) : '';
  r.description = str(p.description, 2000);
  r.note = str(p.note, 2000);
  if (r.kind === 'receipt') {
    if (!Array.isArray(p.receipts) || p.receipts.length !== r.receipts.length) fail(400, 'Кількість фото не можна змінювати цією операцією.');
    r.receipts = r.receipts.map((x, i) => ({
      ...x,
      amount: amount(p.receipts[i].amount, 100000000000),
      note: str(p.receipts[i].note, 160)
    }));
    r.amount = total(r.receipts) / 100;
    if (!Object.hasOwn(RECEIPT_TYPES, p.receiptType)) fail(400, 'Оберіть категорію чеків.');
    r.receiptType = p.receiptType;
    r.title = r.category = receiptLabel(r);
  } else if (Array.isArray(p.workItems) && p.workItems.length) {
    Object.assign(r, checkWorks(p.workItems));
    r.workFlags = [];
  } else if (r.legacy) {
    r.title = str(p.title, 2000, true);
    r.amount = amount(p.amount, 100000000000);
  } else fail(400, 'Вкажіть роботи.');
  if (r.stage === 'approved') {
    r.approved = r.kind === 'receipt' ? r.amount : amount(p.approved, cents(r.amount));
    if (r.legacy) r.legacy.approvalAdjustment = Math.round(((r.legacy.approvalAdjustment || 0) + r.approved - before.approved) * 100) / 100;
  }
  if (r.legacy?.missingRequired && r.project !== 'Не вказано' && r.person !== 'Не вказано' && r.amount > 0) r.legacy.missingRequired = false;
  (r.revisions ??= []).push({
    date: now(),
    actor: actorName(u),
    reason,
    before
  });
  audit(r, u, 'Редагування заявки: ' + reason + ' · Сума ' + money(before.amount) + ' → ' + money(r.amount) + ' · Об’єкт ' +
    before.project +
    ' → ' +
    r.project);
  if (r.stage === 'approved') correction(r, u, 'Редагування заявки', reason, '№' + (r.legacy?.sourceNumber || '') + ' · ' + before.project + ' → ' + r.project + '; сума ' +
    money(before.amount) +
    ' → ' +
    money(r.amount) +
    '; погоджено ' +
    money(before.approved) +
    ' → ' +
    money(r.approved) +
    '. Звірити облік, не дублювати оплату або звіт.');
}
export { editPtoRequest };
