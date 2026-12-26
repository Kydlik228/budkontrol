const xmlEscape = s => String(s ?? '').replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, '').replace(/[&<>"']/g, c => ({
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&apos;'
})[c]);

function excelCol(i) {
  let s = '';
  for (i++; i; i = Math.floor((i - 1) / 26)) s = String.fromCharCode(65 + (i - 1) % 26) + s;
  return s;
}

function createXlsx(sheets) {
  const prefix = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
    ns = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
    rel = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
  const files = {};
  files['[Content_Types].xml'] = prefix +
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' +
    sheets.map((_, i) => '<Override PartName="/xl/worksheets/sheet' + (i + 1) +
    '.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>').join('') +
    '</Types>';
  files['_rels/.rels'] = prefix +
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="' +
    rel +
    '/officeDocument" Target="xl/workbook.xml"/></Relationships>';
  files['xl/workbook.xml'] = prefix + '<workbook xmlns="' + ns + '" xmlns:r="' + rel + '"><sheets>' +
    sheets.map((s, i) => '<sheet name="' + xmlEscape(s.name) + '" sheetId="' + (i + 1) + '" r:id="rId' + (i + 1) + '"/>').join('') +
    '</sheets></workbook>';
  files['xl/_rels/workbook.xml.rels'] = prefix +
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
    sheets.map((_, i) => '<Relationship Id="rId' + (i + 1) + '" Type="' + rel + '/worksheet" Target="worksheets/sheet' + (i + 1) +
    '.xml"/>').join('') +
    '</Relationships>';
  sheets.forEach((s, i) => {
    const max = Math.max(1, ...s.rows.map(r => r.length)),
      range = 'A1:' + excelCol(max - 1) + Math.max(1, s.rows.length);
    files['xl/worksheets/sheet' + (i + 1) + '.xml'] = prefix + '<worksheet xmlns="' + ns + '"><dimension ref="' + range +
      '"/><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>' + Array.from({
      length: max
    }, (_, j) => '<col min="' + (j + 1) + '" max="' + (j + 1) + '" width="' + (j === 0 ? 13 : 24) + '" customWidth="1"/>').join('') + '</cols><sheetData>' + s.rows.map((r, j) => '<row r="' + (j + 1) + '">' + r.map((v, k) => {
      const a = excelCol(k) + (j + 1);
      return typeof v === 'number' && Number.isFinite(v) ? '<c r="' + a + '"><v>' + v + '</v></c>' : '<c r="' + a +
        '" t="inlineStr"><is><t xml:space="preserve">' + xmlEscape(v) + '</t></is></c>';
    }).join('') + '</row>').join('') + '</sheetData><autoFilter ref="' + range + '"/></worksheet>';
  });
  return zipStore(files);
}

// Standard ZIP with uncompressed UTF-8 OOXML members and CRC-32.
function zipStore(files) {
  const encoder = new TextEncoder(),
    chunks = [],
    central = [];
  let offset = 0,
    centralSize = 0;
  const crcTable = Array.from({
    length: 256
  }, (_, i) => {
    let c = i;
    for (let j = 0; j < 8; j++) c = c & 1 ? 0xedb88320 ^ c >>> 1 : c >>> 1;
    return c >>> 0;
  });
  const crc = b => {
    let c = 0xffffffff;
    for (const x of b) c = crcTable[(c ^ x) & 255] ^ c >>> 8;
    return (c ^ 0xffffffff) >>> 0;
  };
  for (const [name, value] of Object.entries(files)) {
    const n = encoder.encode(name),
      data = encoder.encode(value),
      c = crc(data),
      h = new Uint8Array(30),
      v = new DataView(h.buffer);
    v.setUint32(0, 0x04034b50, true);
    v.setUint16(4, 20, true);
    v.setUint16(6, 0x800, true);
    v.setUint32(14, c, true);
    v.setUint32(18, data.length, true);
    v.setUint32(22, data.length, true);
    v.setUint16(26, n.length, true);
    chunks.push(h, n, data);
    const ch = new Uint8Array(46),
      cv = new DataView(ch.buffer);
    cv.setUint32(0, 0x02014b50, true);
    cv.setUint16(4, 20, true);
    cv.setUint16(6, 20, true);
    cv.setUint16(8, 0x800, true);
    cv.setUint32(16, c, true);
    cv.setUint32(20, data.length, true);
    cv.setUint32(24, data.length, true);
    cv.setUint16(28, n.length, true);
    cv.setUint32(42, offset, true);
    central.push(ch, n);
    centralSize += ch.length + n.length;
    offset += h.length + n.length + data.length;
  }
  const end = new Uint8Array(22),
    ev = new DataView(end.buffer),
    count = Object.keys(files).length;
  ev.setUint32(0, 0x06054b50, true);
  ev.setUint16(8, count, true);
  ev.setUint16(10, count, true);
  ev.setUint32(12, centralSize, true);
  ev.setUint32(16, offset, true);
  return new Blob([...chunks, ...central, end], {
    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
  });
}

export { createXlsx };
