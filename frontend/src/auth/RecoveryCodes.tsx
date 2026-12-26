function RecoveryCodes({ codes }: { codes: string[] }) {
  return (
    <>
      <p>
        Збережіть резервні коди. Вони допоможуть увійти, якщо телефон загубиться. Кожен діє один раз, і більше ми їх не
        покажемо.
      </p>
      <pre className="rounded-[10px] bg-page p-4 text-center select-all">{codes.join('\n')}</pre>
    </>
  )
}

export default RecoveryCodes
