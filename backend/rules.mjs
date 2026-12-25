import { readFileSync } from 'node:fs';
import {
  Fail,
  actorName,
  amount,
  canRead,
  cents,
  date,
  fail,
  money,
  now,
  str,
  teams,
  today,
  total
} from './validation.mjs';
import { applyFields, applyReceiptFields, reviewWorkFlags } from './fields.mjs';
import { adjustLegacyReport, audit, correction, noOf, readBalances } from './balances.mjs';
import { transferReport } from './transfer.mjs';
import { editPtoRequest } from './edit.mjs';

async function operation(env, u, p, uploads) {
  const a = p.action;
  if (a === 'new' || a === 'newReceipt') {
    if (u.role !== 'foreman' || !teams.includes(u.engineer)) fail(403, 'Лише призначений прораб подає заявки.');
    str(p.clientId, 80, true);
    const fields = a === 'newReceipt' ? await applyReceiptFields(env, u, p, uploads) : await applyFields(env, u, p),
      r = {
        ...fields,
        person: u.name,
        created: now(),
        stage: 'new',
        approved: 0,
        note: '',
        review: null,
        payments: [],
        reports: [],
        refunds: [],
        history: [],
        files: fields.files || uploads.map(f => f.name),
        attachments: fields.attachments || uploads
      };
    audit(r, u, (r.kind === 'receipt' ? 'Подано відшкодування чеків на ' : 'Подано заявку на ') + money(r.amount));
    env.changes = [{
      id: env.next,
      creator: u.email,
      record: r
    }];
    return {
      id: env.next
    };
  }
  if (!Number.isSafeInteger(p.id) || !Number.isSafeInteger(p.version)) fail(400, 'Некоректний номер версії.');
  const row = env.rows.find(x => x.id === p.id);
  if (!row || !canRead(u, row)) fail(404, 'Заявку не знайдено.');
  if (row.version !== p.version) fail(409, 'Заявку вже змінив інший працівник. Оновіть та перевірте її перед повторною операцією.');
  const r = JSON.parse(row.record),
    b = readBalances(r),
    owned = u.role === 'foreman' && row.creator_email === u.email,
    note = str(p.note, 2000);
  if (r.stage === 'cancelled') fail(409, 'Заявку відкликано. Перевірте кошик.');
  const editableDraft = owned && ['new', 'returned'].includes(r.stage) && r.approved === 0 && !r.payments.length && !r.reports.length && !r.refunds.length && !r.posting;
  if (a === 'transferReport') return await transferReport(env, u, row, r, p);
  if (r.legacy?.missingRequired && !['ptoEdit', 'correct1c', 'cancelRequest'].includes(a)) fail(409, 'В історичній заявці бракує вихідних даних. Потрібна звірка з ПТО.');
  if (a === 'cancelRequest' && (editableDraft || ['pto', 'administrator'].includes(u.role))) {
    if (p.confirmed !== true) fail(400, 'Підтвердьте переміщення заявки до кошика.');
    r.cancelledByRole = u.role;
    r.stage = 'cancelled';
    r.cancelledAt = now();
    r.cancelledBy = actorName(u);
    audit(r, u, editableDraft ? 'Прораб відкликав заявку до погодження ПТО' : 'Заявку видалено з робочого реєстру');
  } else if (a === 'ptoEdit' && ['administrator', 'pto'].includes(u.role)) {
    const previous = r.person;
    await editPtoRequest(env, u, r, p);
    if (p.person && p.person !== previous) {
      const m = env.members.find(x => x.name === str(p.person, 100, true));
      if (!m || !teams.includes(m.engineer)) fail(400, 'Оберіть активного прораба з призначеною командою.');
      r.person = m.name;
      r.engineer = m.engineer;
      row.creator_email = m.email;
      audit(r, u, 'Змінено прораба: ' + previous + ' → ' + r.person);
      if (r.stage === 'approved' && r.corrections?.length) r.corrections.at(-1).detail += ' · Прораб: ' + previous + ' → ' + r.person;
      if (r.legacy?.missingRequired && r.project !== 'Не вказано' && r.amount > 0) r.legacy.missingRequired = false;
    }
  } else if (a === 'editReport' && ['administrator', 'pto'].includes(u.role)) {
    const x = r.reports.find(x => x.id === p.reportId && x.state !== 'moved');
    if (!x) fail(404, 'Розписку не знайдено.');
    const reason = str(p.reason, 2000, true),
      before = {
        amount: x.amount,
        date: x.date,
        note: x.note,
        posting: x.posting || null
      };
    x.amount = amount(p.amount, 100000000000);
    x.date = p.date && p.date !== String(x.date || '').slice(0, 10) ? date(p.date) : x.date;
    x.note = str(p.note, 2000);
    if (x.state === 'accepted') adjustLegacyReport(r, x, x.amount - before.amount);
    (x.revisions ??= []).push({
      date: now(),
      actor: actorName(u),
      reason,
      before
    });
    audit(r, u, 'Виправлено розписку: ' + money(before.amount) + ' → ' + money(x.amount) + ' · ' + reason);
    if (x.state === 'accepted') correction(r, u, 'Виправлення розписки', reason, '№' + noOf(r, row.id) + ' · ' + money(before.amount) + ' → ' + money(x.amount) + ' · ' + (x.posting ? 'Виправити попереднє проведення 1С.' : 'Звірити перед проведенням; не дублювати.'));
  } else if (a === 'correct1c' && ['administrator', 'accountant'].includes(u.role)) {
    const c = (r.corrections || []).find(x => x.id === p.correctionId && !x.posting);
    if (!c) fail(409, 'Коригування вже проведено або не знайдено.');
    c.posting = {
      date: now(),
      actor: actorName(u),
      reference: str(p.reference, 120)
    };
    audit(r, u, 'Коригування в 1С підтверджено: ' + c.detail);
  } else if (a === 'editReceipt' && editableDraft && r.kind === 'receipt') {
    const wasReturned = r.stage === 'returned',
      oldAmount = r.amount;
    const fields = await applyReceiptFields(env, u, p, uploads, r),
      archive = [...(r.archivedAttachments || []), ...(r.attachments || []).filter(f => !fields.attachments.some(x => x.key === f.key))];
    (r.revisions ??= []).push({
      date: now(),
      actor: actorName(u),
      reason: 'Редагування прорабом до погодження',
      before: {
        project: r.project,
        amount: r.amount,
        description: r.description,
        receipts: r.receipts,
        receiptType: r.receiptType,
        note: r.note
      }
    });
    Object.assign(r, fields, {
      stage: 'new',
      note: '',
      archivedAttachments: archive
    });
    audit(r, u, (wasReturned ? 'Повторно подано відшкодування чеків на ' : 'Відшкодування відредаговано до погодження: ' + money(oldAmount) + ' → ') +
      money(r.amount));
  } else if (a === 'edit' && editableDraft && r.kind !== 'receipt') {
    const keys = p.removePhotos ?? [],
      prior = r.attachments || [];
    if (!Array.isArray(keys) || keys.some(k => !prior.some(f => f.imageType && f.key === k))) fail(400, 'Перевірте фото для видалення.');
    const removed = prior.filter(f => keys.includes(f.key));
    if (removed.length) {
      r.archivedAttachments = [...(r.archivedAttachments || []), ...removed];
      r.attachments = prior.filter(f => !keys.includes(f.key));
      r.files = r.files.filter(name => !removed.some(f => f.name === name) || r.attachments.some(f => f.name === name));
      audit(r, u, 'Вилучено фото із заявки: ' + removed.length);
    }
    const wasReturned = r.stage === 'returned',
      oldAmount = r.amount,
      fields = await applyFields(env, u, p, r);
    (r.revisions ??= []).push({
      date: now(),
      actor: actorName(u),
      reason: 'Редагування прорабом до погодження',
      before: {
        project: r.project,
        amount: r.amount,
        workItems: r.workItems,
        executor: r.executor,
        description: r.description,
        due: r.due,
        note: r.note,
        workFlags: r.workFlags
      }
    });
    Object.assign(r, fields, {
      stage: 'new',
      note: '',
      workFlags: [],
      files: [...r.files, ...uploads.map(x => x.name)],
      attachments: [...(r.attachments || []), ...uploads]
    });
    audit(r, u, wasReturned ? 'Повторно подано заявку' : 'Заявку відредаговано до погодження: ' + money(oldAmount) + ' → ' + money(r.amount));
  } else if (a === 'approve' && ['administrator', 'pto'].includes(u.role) && r.stage === 'new') {
    r.approved = amount(p.amount, cents(r.amount));
    if (r.kind === 'receipt' && r.approved !== r.amount) fail(400, 'Відшкодування погоджується на повну суму чеків. Якщо суми не збігаються, поверніть заявку.');
    const flags = reviewWorkFlags(r, p, note);
    r.stage = 'approved';
    r.review = now();
    r.note = note;
    audit(r, u, 'Погоджено ' + money(r.approved) + flags + (note ? ' · Коментар: ' + note : ''));
    if (r.kind === 'receipt') audit(r, u, 'Автоматично відзвітовано ' + money(r.approved) +
      ' за чеками; передано в бухгалтерію для проведення в 1С.');
  } else if (a === 'return' && ['administrator', 'pto'].includes(u.role) && r.stage === 'new') {
    r.note = str(p.note, 2000, true);
    const flags = reviewWorkFlags(r, p, r.note);
    r.stage = 'returned';
    audit(r, u, 'Повернуто на доопрацювання: ' + r.note + flags);
  } else if (a === 'pay' && ['administrator', 'accountant'].includes(u.role) && r.stage === 'approved') {
    const val = amount(p.amount, b.due),
      d = date(p.date);
    if (d > today()) fail(400, 'Дата оплати не може бути в майбутньому.');
    const method = p.method;
    if (!['Безготівково', 'Готівка', 'Не вказано'].includes(method)) fail(400, 'Оберіть спосіб оплати.');
    r.payments.push({
      amount: val,
      date: d,
      method,
      note,
      actor: actorName(u)
    });
    audit(r, u, 'Зафіксовано оплату ' + money(val));
  } else if (a === 'report' && owned && r.kind !== 'receipt' && r.stage === 'approved') {
    const val = amount(p.amount, b.reportAvailable);
    r.reports.push({
      id: crypto.randomUUID(),
      amount: val,
      date: now(),
      note,
      state: 'pending',
      files: uploads.map(x => x.name),
      attachments: uploads
    });
    audit(r, u, 'Подано звіт ' + money(val));
  } else if (['acceptReport', 'rejectReport'].includes(a) && ['administrator', 'pto'].includes(u.role)) {
    const report = r.reports.find(x => x.id === p.reportId && x.state === 'pending');
    if (!report) fail(409, 'Звіт вже оброблено.');
    report.state = a === 'acceptReport' ? 'accepted' : 'rejected';
    report.comment = a === 'rejectReport' ? str(p.note, 2000, true) : note;
    report.review = now();
    audit(r, u, (a === 'acceptReport' ? 'Погоджено звіт ' : 'Повернуто звіт ') + money(report.amount));
  } else if (a === 'post1c' && ['administrator', 'accountant'].includes(u.role)) {
    const target = r.kind === 'receipt' ? r.stage === 'approved' && p.reportId === 'receipt' ? r : null : r.reports.find(x => x.id === p.reportId && x.state === 'accepted');
    if (!target) fail(409, 'Спочатку ПТО має погодити звіт або відшкодування.');
    if (target.posting) fail(409, 'Операцію вже проведено в 1С.');
    if (typeof p.reference !== 'string' || !p.reference.trim()) fail(400, 'Введіть номер документа 1С або «нема».');
    target.posting = {
      date: now(),
      actor: actorName(u),
      reference: str(p.reference, 120, true)
    };
    audit(r, u, 'Підтверджено проведення в 1С: ' + money(r.kind === 'receipt' ? r.approved : target.amount) + (target.posting.reference ? ' · ' + target.posting.reference : ''));
  } else if (a === 'refund' && ['administrator', 'accountant'].includes(u.role) && r.kind !== 'receipt' && r.stage === 'approved') {
    const val = amount(p.amount, b.refundAvailable),
      d = date(p.date);
    if (d > today()) fail(400, 'Дата не може бути в майбутньому.');
    r.refunds.push({
      amount: val,
      date: d,
      note: str(p.note, 2000, true),
      actor: actorName(u)
    });
    audit(r, u, 'Повернення залишку ' + money(val));
  } else fail(403, 'Дія недоступна для вашої ролі або поточного статусу.');
  if (JSON.stringify(r).length > 600000) fail(409, 'Заявка досягла ліміту розміру.');
  env.changes = [{
    id: row.id,
    creator: row.creator_email,
    record: r
  }];
  return {
    id: row.id
  };
}
const env = JSON.parse(readFileSync(0, 'utf8'));
try {
  const result = await operation(env, env.user, env.payload, env.uploads);
  for (const {
    record: r
  } of env.changes) {
    if (JSON.stringify(r).length > 600000) fail(409, 'Заявка досягла ліміту розміру.');
    if (['transferReport', 'editReport', 'ptoEdit'].includes(env.payload.action) && r.stage === 'approved' && (total(r.payments) > cents(r.approved) || total(r.refunds) + total(r.reports.filter(x => ['accepted', 'pending'].includes(x.state))) > cents(r.approved))) fail(400, 'Перевищено погоджену суму. Перевірте оплату та звіти.');
  }
  console.log(JSON.stringify({
    result,
    changes: env.changes
  }));
} catch (e) {
  if (!(e instanceof Fail)) throw e;
  console.log(JSON.stringify({
    error: e.message,
    status: e.status
  }));
}
