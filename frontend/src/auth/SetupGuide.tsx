import type { TwoFactorSetup } from '../types'

// QR-код, який сканують у Google Authenticator.
function SetupGuide({ setup }: { setup: TwoFactorSetup }) {
  return (
    <>
      <p>Відкрийте Google Authenticator, натисніть «+» і відскануйте QR-код.</p>
      {/* SVG створює наш сервер, даних від користувачів у ньому немає. */}
      <div
        role="img"
        aria-label="QR-код для Google Authenticator"
        className="mx-auto [&_svg]:size-[220px]"
        dangerouslySetInnerHTML={{ __html: setup.qr }}
      />
      <p className="text-center text-sm">
        Або введіть ключ вручну:
        <code className="mt-1 block text-base break-words select-all">{setup.secret.match(/.{1,4}/g)?.join(' ')}</code>
      </p>
    </>
  )
}

export default SetupGuide
