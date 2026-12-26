import { createZip } from './zip'

type Cell = string | number | null | undefined

export interface Sheet {
  name: string
  rows: Cell[][] // перший рядок — заголовки
}

const XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
const SHEET_NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
const REL_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
const PACKAGE_NS = 'http://schemas.openxmlformats.org/package/2006'
const CONTENT_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml'

const ENTITIES: Record<string, string> = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;' }
// Керівні символи в XML заборонені: Excel не відкрив би файл.
// oxlint-disable-next-line no-control-regex
const FORBIDDEN = /[\x00-\x08\x0b\x0c\x0e-\x1f]/g

const escapeXml = (value: Cell) => String(value ?? '').replace(FORBIDDEN, '').replace(/[&<>"']/g, char => ENTITIES[char])

// 0 → A, 25 → Z, 26 → AA
function columnName(index: number) {
  let name = ''
  for (let rest = index + 1; rest; rest = Math.floor((rest - 1) / 26)) {
    name = String.fromCharCode(65 + ((rest - 1) % 26)) + name
  }
  return name
}

function cellXml(value: Cell, address: string) {
  if (typeof value === 'number' && Number.isFinite(value)) return `<c r="${address}"><v>${value}</v></c>`
  return `<c r="${address}" t="inlineStr"><is><t xml:space="preserve">${escapeXml(value)}</t></is></c>`
}

function sheetXml({ rows }: Sheet) {
  const width = Math.max(1, ...rows.map(row => row.length))
  const range = `A1:${columnName(width - 1)}${Math.max(1, rows.length)}`
  const columns = Array.from({ length: width }, (_, i) =>
    `<col min="${i + 1}" max="${i + 1}" width="${i ? 24 : 13}" customWidth="1"/>`).join('')
  const data = rows.map((row, r) =>
    `<row r="${r + 1}">${row.map((value, c) => cellXml(value, `${columnName(c)}${r + 1}`)).join('')}</row>`).join('')
  // Перший рядок закріплено, на всі стовпці ввімкнено фільтр.
  return `${XML}<worksheet xmlns="${SHEET_NS}"><dimension ref="${range}"/><sheetViews><sheetView workbookViewId="0">` +
    '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>' +
    `<cols>${columns}</cols><sheetData>${data}</sheetData><autoFilter ref="${range}"/></worksheet>`
}

export function createXlsx(sheets: Sheet[]) {
  const each = (render: (sheet: Sheet, number: number) => string) => sheets.map((sheet, i) => render(sheet, i + 1)).join('')
  const files: Record<string, string> = {
    '[Content_Types].xml': `${XML}<Types xmlns="${PACKAGE_NS}/content-types">` +
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
      '<Default Extension="xml" ContentType="application/xml"/>' +
      `<Override PartName="/xl/workbook.xml" ContentType="${CONTENT_TYPE}.sheet.main+xml"/>` +
      each((_, n) => `<Override PartName="/xl/worksheets/sheet${n}.xml" ContentType="${CONTENT_TYPE}.worksheet+xml"/>`) +
      '</Types>',
    '_rels/.rels': `${XML}<Relationships xmlns="${PACKAGE_NS}/relationships">` +
      `<Relationship Id="rId1" Type="${REL_NS}/officeDocument" Target="xl/workbook.xml"/></Relationships>`,
    'xl/workbook.xml': `${XML}<workbook xmlns="${SHEET_NS}" xmlns:r="${REL_NS}"><sheets>` +
      each((sheet, n) => `<sheet name="${escapeXml(sheet.name)}" sheetId="${n}" r:id="rId${n}"/>`) +
      '</sheets></workbook>',
    'xl/_rels/workbook.xml.rels': `${XML}<Relationships xmlns="${PACKAGE_NS}/relationships">` +
      each((_, n) => `<Relationship Id="rId${n}" Type="${REL_NS}/worksheet" Target="worksheets/sheet${n}.xml"/>`) +
      '</Relationships>',
  }
  sheets.forEach((sheet, i) => {
    files[`xl/worksheets/sheet${i + 1}.xml`] = sheetXml(sheet)
  })
  return createZip(files, `${CONTENT_TYPE}.sheet`)
}
