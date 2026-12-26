import type { ReactNode } from 'react'
import { BrowserRouter, Navigate, Outlet, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './auth/AuthProvider'
import ProtectedRoute from './auth/ProtectedRoute'
import Layout from './components/Layout'
import Toast from './components/Toast'
import { NAV_ITEMS } from './office/navigation'
import { useOffice } from './office/OfficeContext'
import { OfficeProvider } from './office/OfficeProvider'
import ApprovalsPage from './pages/ApprovalsPage'
import BackupPage from './pages/BackupPage'
import ClosedPage from './pages/ClosedPage'
import DashboardPage from './pages/DashboardPage'
import HelpPage from './pages/HelpPage'
import HistoryPage from './pages/HistoryPage'
import LedgerPage from './pages/LedgerPage'
import LoginPage from './pages/LoginPage'
import PaymentsPage from './pages/PaymentsPage'
import PostingPage from './pages/PostingPage'
import ProjectsPage from './pages/ProjectsPage'
import ReportsPage from './pages/ReportsPage'
import RequestsPage from './pages/RequestsPage'
import StaffPage from './pages/StaffPage'
import TrashPage from './pages/TrashPage'

const PAGES: Record<string, ReactNode> = {
  '/': <DashboardPage />,
  '/requests': <RequestsPage />,
  '/closed': <ClosedPage />,
  '/approvals': <ApprovalsPage />,
  '/reports': <ReportsPage />,
  '/trash': <TrashPage />,
  '/payments': <PaymentsPage />,
  '/posting': <PostingPage />,
  '/issued': <LedgerPage key="issued" type="issued" />,
  '/reported': <LedgerPage key="reported" type="reported" />,
  '/history': <HistoryPage />,
  '/projects': <ProjectsPage />,
  '/staff': <StaffPage />,
  '/backup': <BackupPage />,
  '/help': <HelpPage />,
}

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<ProtectedRoute />}>
            <Route element={<OfficeProvider><Outlet /></OfficeProvider>}>
              <Route element={<Layout />}>
                {Object.entries(PAGES).map(([path, page]) => (
                  <Route key={path} path={path} element={<AllowedPage path={path}>{page}</AllowedPage>} />
                ))}
                <Route path="*" element={<Navigate to="/" replace />} />
              </Route>
            </Route>
          </Route>
        </Routes>
      </BrowserRouter>
      <Toast />
    </AuthProvider>
  )
}

// Сторінку, якої немає в меню цієї ролі, не можна відкрити й за адресою.
function AllowedPage({ path, children }: { path: string; children: ReactNode }) {
  const { role } = useOffice()
  const item = NAV_ITEMS.find(entry => entry.path === path)
  return item?.allowed(role) ? children : <Navigate to="/" replace />
}

export default App
