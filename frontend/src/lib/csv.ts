import { downloadBlob } from './download'

type Cell = string | number | null | undefined

function escapeCell(value: Cell) {
  let text = String(value ?? '')
  // Excel виконав би такий текст як формулу.
  if (/^[=+\-@\t\r]/.test(text)) text = `'${text}`
  return `"${text.replaceAll('"', '""')}"`
}

// BOM і крапка з комою потрібні, щоб Excel правильно відкрив українські літери й стовпці.
export const toCsv = (rows: Cell[][]) =>
  '\ufeff' + rows.map(row => row.map(escapeCell).join(';')).join('\r\n')

export const downloadCsv = (rows: Cell[][], name: string) =>
  downloadBlob(new Blob([toCsv(rows)], { type: 'text/csv;charset=utf-8' }), name)
