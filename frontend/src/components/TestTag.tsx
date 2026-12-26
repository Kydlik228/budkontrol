import { useOffice } from '../office/OfficeContext'

function TestTag() {
  const { user } = useOffice()
  if (!user.tester) return null
  return <span className="rounded bg-[#b91c1c] px-1.5 py-1 align-middle text-[11px] font-bold tracking-wide text-white">ТЕСТ</span>
}

export default TestTag
