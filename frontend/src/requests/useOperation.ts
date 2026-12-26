import { ApiError, apiPost } from '../api'
import { useDialog } from '../dialog/DialogContext'
import { readUploads } from '../files/uploads'
import { notify } from '../lib/notify'
import { useOffice } from '../office/OfficeContext'
import type { Request } from '../types'

interface Options {
  message: string
  files?: File[]
  closeAll?: boolean // закрити й картку заявки, з якої відкрили форму
}

// Номер і версія заявки. За версією сервер помічає, що її вже змінив хтось інший.
export const requestBody = (action: string, request: Request | undefined, fields: object = {}) =>
  ({ action, ...(request && { id: request.id, version: request.version }), ...fields })

// Надсилає зміну, закриває вікно з формою та оновлює дані кабінету.
export function useOperation() {
  const { refresh } = useOffice()
  const dialog = useDialog()

  return async (body: object, { message, files = [], closeAll }: Options, path = '/operation') => {
    try {
      await apiPost(path, { ...body, _uploads: await readUploads(files) })
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        dialog.close()
        refresh().catch(() => {})
        notify(error.message)
      }
      throw error
    }
    if (closeAll) dialog.closeAll()
    else dialog.close()
    await refresh().then(() => notify(message), () => notify('Збережено. Оновіть сторінку.'))
  }
}
