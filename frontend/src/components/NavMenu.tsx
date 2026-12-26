import { NavLink } from 'react-router-dom'
import { NAV_ITEMS, navTitle } from '../office/navigation'
import { useOffice } from '../office/OfficeContext'

export const navButtonClass = 'flex w-full items-center gap-3 rounded-lg px-2.5 py-3 text-left text-[15px] text-[#bfccda] hover:bg-[#274b67] hover:text-white'

function NavMenu({ onSelect }: { onSelect: () => void }) {
  const office = useOffice()

  return (
    <nav className="flex flex-col gap-1">
      {NAV_ITEMS.filter(item => item.allowed(office.role)).map(item => {
        const count = item.count?.(office.requests, office.role) ?? 0
        return (
          <NavLink
            key={item.path}
            to={item.path}
            end
            onClick={onSelect}
            className={({ isActive }) => `${navButtonClass} ${isActive ? 'bg-[#305d7b] text-white shadow-[inset_4px_0_#53d9be]' : ''}`}
          >
            <svg viewBox="0 0 24 24" aria-hidden="true" className="size-5 shrink-0 fill-none stroke-current stroke-[1.6]">
              <path d={item.icon} />
            </svg>
            {navTitle(item, office)}
            {count > 0 && <span className="ml-auto rounded bg-[#40586b] px-1.5 py-0.5 text-xs">{count}</span>}
          </NavLink>
        )
      })}
    </nav>
  )
}

export default NavMenu
