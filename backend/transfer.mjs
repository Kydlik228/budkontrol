import { amount, cents, fail, money, now, str, total } from './validation.mjs';
import { adjustLegacyReport, audit, correction, noOf } from './balances.mjs';

async function transferReport(env, u, row, r, p) {
  if (!['administrator', 'pto'].includes(u.role)) fail(403, 'Лише ПТО переносить розписки.');
  const source = r.reports.find(x => x.id === p.reportId && ['accepted', 'pending'].includes(x.state));
  if (!source || r.kind === 'receipt') fail(400, 'Оберіть активну розписку за роботи.');
  const reason = str(p.reason, 2000, true);
  if (!Array.isArray(p.targets) || p.targets.length < 1 || p.targets.length > 10) fail(400, 'Виберіть від 1 до 10 заявок.');
  const ids = new Set(),
    alloc = p.targets.map(x => {
      if (!Number.isSafeInteger(x.id) || !Number.isSafeInteger(x.version) || x.id === row.id || ids.has(x.id)) fail(400, 'Оберіть різні інші заявки.');
      ids.add(x.id);
      return {
        ...x,
        amount: amount(x.amount, cents(source.amount))
      };
    });
  if (total(alloc) !== cents(source.amount)) fail(400, 'Сума всіх частин має точно дорівнювати сумі розписки.');
  const rows = [{
      row,
      record: r
    }],
    original = {
      ...source
    },
    label = noOf(r, row.id);
  for (const a of alloc) {
    const dst = env.rows.find(x => x.id === a.id);
    if (!dst || dst.version !== a.version) fail(409, 'Одна із заявок змінилась. Оновіть та повторіть.');
    const t = JSON.parse(dst.record);
    if (t.kind === 'receipt' || t.stage !== 'approved' || t.legacy?.missingRequired) fail(400, 'Переносити можна лише на погоджені заявки за роботи, включно із закритими.');
    if (dst.creator_email !== row.creator_email && !p.crossForeman) fail(400, 'Підтвердіть перенесення документів до заявки іншого прораба.');
    rows.push({
      row: dst,
      record: t,
      allocation: a
    });
  }
  const details = 'Розписка ' + money(source.amount) + ' із №' + label + ' → ' + rows.slice(1).map(({
    row,
    record,
    allocation
  }) => '№' + noOf(record, row.id) + ' (' + record.project + '): ' + money(allocation.amount)).join('; ');
  const c = correction(r, u, 'Перенесення розписки', reason, details + (source.posting ? ' · Виправити попереднє проведення 1С.' : ' · У 1С провести за новими заявками; не дублювати проведення.'));
  c.original = {
    reportId: source.id,
    amount: source.amount,
    date: source.date,
    posting: source.posting || null,
    sourceNo: label,
    targets: alloc.map(a => ({
      id: a.id,
      amount: a.amount
    }))
  };
  if (source.state === 'accepted') adjustLegacyReport(r, source, -source.amount);
  source.state = 'moved';
  source.movedTo = alloc.map(a => ({
    id: a.id,
    amount: a.amount
  }));
  source.correctionId = c.id;
  source.movedAt = now();
  for (const {
    row: dst,
    record: t,
    allocation: a
  } of rows.slice(1)) {
    const imported = {
      ...original,
      id: crypto.randomUUID(),
      amount: a.amount,
      historical: false,
      summaryOnly: false,
      state: original.state,
      transferredFrom: {
        id: row.id,
        number: label,
        reportId: original.id,
        correctionId: c.id
      },
      date: original.date,
      note: original.note || '',
      files: [...(original.files || [])],
      attachments: [...(original.attachments || [])]
    };
    delete imported.movedTo;
    delete imported.movedAt;
    delete imported.correctionId;
    t.reports.push(imported);
    audit(t, u, 'Перенесено розписку з №' + label + ' на ' + money(a.amount) + ' · ' + reason + ' · Коригування ' + c.id);
  }
  env.changes = rows.map(({
    row,
    record
  }) => ({
    id: row.id,
    creator: row.creator_email,
    record
  }));
  return {
    id: row.id
  };
}
export { transferReport };
