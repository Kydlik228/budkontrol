import { ROLE, actorName, cents, fail, now, total } from './validation.mjs';

function audit(r, u, action) {
  if (r.history.length > 1500) fail(409, 'Ліміт операцій заявки. Зверніться до адміністратора.');
  r.history.push({
    date: now(),
    actor: actorName(u),
    role: ROLE[u.role],
    action
  });
}

function readBalances(r) {
  const paid = total(r.payments);
  if (r.legacy) {
    const l = r.legacy,
      reported = cents(l.sourceReported) + Math.round((l.reportAdjustment || 0) * 100) +
        total(r.reports.filter(x => x.state === 'accepted' && !x.historical)),
      pending = total(r.reports.filter(x => x.state === 'pending')),
      refund = total(r.refunds),
      due = Math.round((l.sourceDue + (l.approvalAdjustment || 0)) * 100) + cents(l.sourcePaid) - paid,
      outstanding = Math.round(l.sourceOutstanding * 100) + paid - cents(l.sourcePaid) - (reported - cents(l.sourceReported)) - refund,
      exempt = Math.max(0, cents(l.sourcePaid) - cents(l.sourceReported) - Math.round(l.sourceOutstanding * 100));
    return {
      due,
      reportAvailable: l.missingRequired ? 0 : Math.max(0, Math.max(cents(r.approved), paid) - reported - pending - refund - exempt),
      refundAvailable: l.missingRequired ? 0 : Math.max(0, outstanding - pending),
      outstanding
    };
  }
  if (r.kind === 'receipt') return {
    due: cents(r.approved) - paid,
    reportAvailable: 0,
    refundAvailable: 0,
    outstanding: 0
  };
  const reported = total(r.reports.filter(x => x.state === 'accepted')),
    pending = total(r.reports.filter(x => x.state === 'pending')),
    refund = total(r.refunds);
  return {
    due: cents(r.approved) - paid,
    reportAvailable: r.stage === 'approved' ? Math.max(0, cents(r.approved) - reported - pending - refund) : 0,
    refundAvailable: Math.max(0, paid - reported - pending - refund),
    outstanding: Math.max(0, paid - reported - refund)
  };
}
const noOf = (r, id) => r.legacy?.sourceNumber ? r.legacy.sourceNumber + ' · Excel' : String(id);
const correction = (r, u, kind, reason, detail) => {
  const c = {
    id: crypto.randomUUID(),
    date: now(),
    actor: actorName(u),
    kind,
    reason,
    detail,
    posting: null
  };
  (r.corrections ??= []).push(c);
  audit(r, u, 'Завдання бухгалтерії · ' + kind + ': ' + detail + ' · Причина: ' + reason);
  return c;
};

function adjustLegacyReport(r, p, delta) {
  if (r.legacy && p.historical) {
    const l = r.legacy;
    l.reportAdjustment = Math.round(((l.reportAdjustment || 0) + delta) * 100) / 100;
    if (l.sourceReported + l.reportAdjustment < 0) fail(400, 'Сума перевищує зведений історичний звіт. Спочатку звірте дані.');
  }
}
export { adjustLegacyReport, audit, correction, noOf, readBalances };
