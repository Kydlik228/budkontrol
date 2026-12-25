import { RECEIPT_TYPES, amount, cents, date, fail, receiptLabel, str, worksOf } from './validation.mjs';

function checkWorks(items) {
  if (!Array.isArray(items) || items.length < 1 || items.length > 15) fail(400, 'Додайте від 1 до 15 робіт.');
  let sum = 0;
  const workItems = items.map(w => {
    const title = str(w?.title, 160, true),
      unit = str(w?.unit, 30, true),
      quantity = w?.quantity,
      price = cents(w?.price);
    if (typeof quantity !== 'number' || !Number.isFinite(quantity) || quantity <= 0 || quantity > 100000000) fail(400, 'Некоректна кількість.');
    const value = Math.round(quantity * price);
    if (!Number.isSafeInteger(value) || value < 0 || value > 100000000000) fail(400, 'Перевірте суму робіт.');
    sum += value;
    return {
      title,
      unit,
      quantity,
      price: price / 100
    };
  });
  if (sum <= 0 || sum > 100000000000) fail(400, 'Загальна сума має бути більшою за нуль і не перевищувати 1 млрд грн.');
  return {
    workItems,
    amount: sum / 100,
    title: workItems[0].title + (workItems.length > 1 ? ' (+ ще ' + (workItems.length - 1) + ')' : ''),
    unit: workItems.length === 1 ? workItems[0].unit : '',
    quantity: workItems.length === 1 ? workItems[0].quantity : null
  };
}

async function projectFor(env, u, value, previous = null) {
  const name = str(value, 160, true),
    project = env.projects.find(x => x.name === name);
  if (!project || !(project.engineer === u.engineer || project.engineer === 'Обидва' || previous?.project === project.name)) fail(400, 'Оберіть об’єкт, закріплений за вашим головним інженером.');
  return project.name;
}

async function applyFields(env, u, p, previous = null) {
  const project = await projectFor(env, u, p.project, previous);
  return {
    ...checkWorks(p.workItems),
    project,
    executor: str(p.executor, 100, true),
    description: str(p.description, 2000),
    due: date(p.due),
    category: 'Роботи',
    engineer: u.engineer
  };
}

async function applyReceiptFields(env, u, p, uploads, previous = null) {
  const receiptType = previous ? previous.receiptType || null : p.receiptType;
  if ((!previous || receiptType !== null) && !Object.hasOwn(RECEIPT_TYPES, receiptType)) fail(400, 'Оберіть категорію відшкодування: матеріали, заправка авто або генератор.');
  if (previous && p.receiptType !== undefined && p.receiptType !== receiptType) fail(400, 'Категорію поданої заявки не можна змінювати.');
  const label = receiptLabel({
    receiptType
  });
  const project = await projectFor(env, u, p.project, previous);
  const items = p.receiptItems;
  if (!Array.isArray(items) || items.length < 1 || items.length > 15) fail(400, 'Додайте від 1 до 15 чеків.');
  let sum = 0;
  const used = new Set(),
    hashes = new Set(),
    receipts = items.map((item, i) => {
      const val = amount(item?.amount, 100000000000);
      sum += cents(val);
      let photo;
      if (Number.isSafeInteger(item.fileIndex) && item.fileIndex >= 0 && item.fileIndex < uploads.length) {
        photo = uploads[item.fileIndex];
        if (used.has(item.fileIndex)) fail(400, 'Кожен чек повинен мати окреме фото.');
        used.add(item.fileIndex);
      } else if (previous && typeof item.photoKey === 'string') photo = (previous.receipts || []).find(x => x.photo.key === item.photoKey)?.photo;
      if (!photo || !photo.imageType) fail(400, 'Додайте фото чека №' + (i + 1) + '.');
      if (hashes.has(photo.digest || photo.key)) fail(400, 'Одне фото не можна додати до двох чеків.');
      hashes.add(photo.digest || photo.key);
      return {
        amount: val,
        note: str(item.note, 160),
        photo
      };
    });
  if (used.size !== uploads.length || sum > 100000000000) fail(400, 'Перевірте фото та підсумкову суму.');
  return {
    kind: 'receipt',
    receiptType,
    category: label,
    title: label,
    project,
    engineer: u.engineer,
    executor: '',
    description: str(p.description, 2000),
    due: date(p.due),
    amount: sum / 100,
    receipts,
    workItems: [],
    unit: '',
    quantity: null,
    files: receipts.map(x => x.photo.name),
    attachments: receipts.map(x => x.photo)
  };
}

function reviewWorkFlags(r, p, note) {
  const positions = p.workFlags === undefined ? [] : p.workFlags;
  const items = worksOf(r);
  if (!Array.isArray(positions) || positions.length > 15 || positions.some(i => !Number.isSafeInteger(i) || i < 1 || i > items.length) || new Set(positions).size !== positions.length) fail(400, 'Позначте лише наявні рядки робіт.');
  if (positions.length && !note) fail(400, 'Додайте коментар ПТО до позначених робіт.');
  r.workFlags = positions.slice().sort((a, b) => a - b);
  return r.workFlags.length ? ' · Зауваження до рядків: ' + r.workFlags.map(i => '№' + i + ' ' + items[i - 1].title).join('; ') : '';
}
export { applyFields, applyReceiptFields, checkWorks, reviewWorkFlags };
