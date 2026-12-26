import Dialog from '../dialog/Dialog'
import { useOffice } from '../office/OfficeContext'
import { openTelegramChat } from '../telegram/miniApp'
import type { Contact } from '../types'
import { buttonClass } from './buttonClass'

function ContactsDialog() {
  const { contacts } = useOffice()

  return (
    <Dialog title="Сповістити про проблему">
      <p>Оберіть адміністратора, щоб відкрити чат у Telegram.</p>
      {contacts.length ? contacts.map(contact => <ContactLink key={contact.id} contact={contact} />) : <p>Немає доступних адміністраторів.</p>}
    </Dialog>
  )
}

function ContactLink({ contact }: { contact: Contact }) {
  const username = /^\w{1,32}$/.test(contact.username) ? contact.username : ''
  const url = username ? `https://t.me/${username}` : `tg://user?id=${encodeURIComponent(contact.id)}`

  return (
    <a href={url} onClick={event => openTelegramChat(url) && event.preventDefault()} className={`${buttonClass()} justify-between!`}>
      {contact.name} <span>{username ? `@${username}` : 'Telegram'} ↗</span>
    </a>
  )
}

export default ContactsDialog
