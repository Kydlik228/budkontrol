// ZIP без стиснення: цього досить, щоб Excel відкрив книгу.
const CRC_TABLE = Array.from({ length: 256 }, (_, index) => {
  let value = index
  for (let bit = 0; bit < 8; bit++) value = value & 1 ? 0xedb88320 ^ (value >>> 1) : value >>> 1
  return value >>> 0
})

function crc32(bytes: Uint8Array) {
  let value = 0xffffffff
  for (const byte of bytes) value = CRC_TABLE[(value ^ byte) & 255] ^ (value >>> 8)
  return (value ^ 0xffffffff) >>> 0
}

// Числа записуються підряд: [розмір у байтах, значення].
function header(fields: [size: 2 | 4, value: number][]) {
  const bytes = new Uint8Array(fields.reduce((total, [size]) => total + size, 0))
  const view = new DataView(bytes.buffer)
  let position = 0
  for (const [size, value] of fields) {
    if (size === 2) view.setUint16(position, value, true)
    else view.setUint32(position, value, true)
    position += size
  }
  return bytes
}

const VERSION = 20
const UTF8_NAMES = 0x800

export function createZip(files: Record<string, string>, type: string) {
  const encoder = new TextEncoder()
  const contents: Uint8Array<ArrayBuffer>[] = []
  const directory: Uint8Array<ArrayBuffer>[] = []
  let offset = 0

  for (const [path, text] of Object.entries(files)) {
    const name = encoder.encode(path)
    const data = encoder.encode(text)
    // Однакова частина обох заголовків: версія, прапорці, метод, час, дата, CRC, розміри, довжина назви й додатка.
    const common: [2 | 4, number][] = [
      [2, VERSION], [2, UTF8_NAMES], [2, 0], [2, 0], [2, 0],
      [4, crc32(data)], [4, data.length], [4, data.length], [2, name.length], [2, 0],
    ]
    const local = header([[4, 0x04034b50], ...common])
    contents.push(local, name, data)
    directory.push(header([[4, 0x02014b50], [2, VERSION], ...common, [2, 0], [2, 0], [2, 0], [4, 0], [4, offset]]), name)
    offset += local.length + name.length + data.length
  }

  const count = Object.keys(files).length
  const directorySize = directory.reduce((total, part) => total + part.length, 0)
  const end = header([[4, 0x06054b50], [2, 0], [2, 0], [2, count], [2, count], [4, directorySize], [4, offset], [2, 0]])
  return new Blob([...contents, ...directory, end], { type })
}
