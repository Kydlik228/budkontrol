import { MAX_FILE_BYTES } from './uploads'

const MAX_SOURCE_BYTES = 40_000_000
const MAX_SIDE = 2400

export function imageFromFrame(source: CanvasImageSource, width: number, height: number) {
  const canvas = document.createElement('canvas')
  const scale = Math.min(1, MAX_SIDE / Math.max(width, height))
  canvas.width = Math.round(width * scale)
  canvas.height = Math.round(height * scale)
  canvas.getContext('2d')?.drawImage(source, 0, 0, canvas.width, canvas.height)
  return new Promise<File>((resolve, reject) => canvas.toBlob(
    blob => blob
      ? resolve(new File([blob], `photo-${Date.now()}.jpg`, { type: 'image/jpeg' }))
      : reject(new Error('Не вдалося створити фото.')),
    'image/jpeg', 0.9,
  ))
}

async function redraw(file: File) {
  const bitmap = await createImageBitmap(file)
  try {
    return await imageFromFrame(bitmap, bitmap.width, bitmap.height)
  } finally {
    bitmap.close()
  }
}

async function readCopy(file: File) {
  const bytes = await file.arrayBuffer()
  if (!bytes.byteLength) throw new Error('Порожній файл')
  return new File([bytes], file.name, { type: file.type })
}

// Копіює фото одразу після вибору: згодом телефон може закрити доступ до файлу. Завеликі зменшує.
export async function copyPhoto(file: File): Promise<File> {
  if (file.size > MAX_SOURCE_BYTES) throw new Error('Фото завелике. Виберіть менший знімок.')
  let copy: File
  try {
    copy = await readCopy(file)
  } catch {
    try {
      return await redraw(file)
    } catch {
      throw new Error('Немає доступу до фото. Збережіть його на телефоні й виберіть знову або зробіть фото камерою.')
    }
  }
  const fits = copy.size <= MAX_FILE_BYTES
  if (fits && /^image\/(jpeg|webp|png|avif)$/.test(copy.type)) return copy
  try {
    return await redraw(copy)
  } catch {
    // Не кожен браузер вміє відкрити HEIC, але сервер його приймає.
    if (fits && /heic|heif/i.test(copy.type)) return copy
    throw new Error('Не вдалося обробити фото. Виберіть JPG або PNG.')
  }
}
