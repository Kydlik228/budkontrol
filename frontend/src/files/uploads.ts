import { sum } from '../lib/finance'

export const MAX_FILE_BYTES = 8_000_000
const MAX_FILES = 15
const MAX_TOTAL_BYTES = 30_000_000

function readBase64(file: File) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result).split(',')[1])
    reader.onerror = () => reject(new Error('Не вдалося прочитати файл'))
    reader.readAsDataURL(file)
  })
}

// Готує файли до надсилання разом із заявкою.
export async function readUploads(files: File[]) {
  const tooLarge = files.some(file => file.size > MAX_FILE_BYTES) || sum(files.map(file => file.size)) > MAX_TOTAL_BYTES
  if (files.length > MAX_FILES || tooLarge) throw new Error('До 15 файлів, 8 МБ кожен і 30 МБ разом.')
  return Promise.all(files.map(async file => ({ name: file.name, data: await readBase64(file) })))
}
