import { Link, Outlet } from 'react-router-dom'
import Brand from './Brand'

function Layout() {
  return (
    <>
      <header className="bg-nav p-4 text-white">
        <Link to="/" className="inline-block"><Brand /></Link>
      </header>
      <main className="p-6">
        <Outlet />
      </main>
    </>
  )
}

export default Layout
