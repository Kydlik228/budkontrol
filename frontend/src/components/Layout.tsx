import { Link, Outlet } from 'react-router-dom'

function Layout() {
  return (
    <div className="min-h-screen bg-slate-100 text-slate-900">
      <header className="bg-slate-900 p-4 text-white">
        <Link to="/" className="font-bold">БудКонтроль</Link>
      </header>
      <main className="p-6">
        <Outlet />
      </main>
    </div>
  )
}

export default Layout
