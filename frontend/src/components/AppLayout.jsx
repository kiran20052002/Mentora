import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

export function AppLayout() {
  const { user, organization, logout } = useAuth()
  const navigate = useNavigate()

  const handleLogout = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  const navLinkClass = ({ isActive }) =>
    `px-3 py-1.5 rounded-lg text-sm font-medium transition ${
      isActive
        ? 'bg-indigo-50 text-indigo-700'
        : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
    }`

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
      <header className="bg-white border-b border-slate-200">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 min-h-16 py-2 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-6">
            <Link to="/dashboard" className="text-lg font-bold text-indigo-600">
              Mentora
            </Link>
            <nav className="flex flex-wrap items-center gap-1">
              <NavLink to="/ai" className={navLinkClass}>
                AI Assistant
              </NavLink>
              <NavLink to="/dashboard" className={navLinkClass}>
                Dashboard
              </NavLink>
              <NavLink to="/contacts" className={navLinkClass}>
                Contacts
              </NavLink>
              <NavLink to="/leads" className={navLinkClass}>
                Leads
              </NavLink>
              <NavLink to="/pipeline" className={navLinkClass}>
                Pipeline
              </NavLink>
              <NavLink to="/trials" className={navLinkClass}>
                Trials
              </NavLink>
              <NavLink to="/students" className={navLinkClass}>
                Students
              </NavLink>
              <NavLink to="/batches" className={navLinkClass}>
                Batches
              </NavLink>
              <NavLink to="/attendance" className={navLinkClass}>
                Attendance
              </NavLink>
              <NavLink to="/academics" className={navLinkClass}>
                Academics
              </NavLink>
              <NavLink to="/fees" className={navLinkClass}>
                Fees
              </NavLink>
              <NavLink to="/reports" className={navLinkClass}>
                Reports
              </NavLink>
              <NavLink to="/settings/organization" className={navLinkClass}>
                Organization
              </NavLink>
            </nav>
          </div>

          <div className="flex items-center gap-4">
            <div className="hidden sm:block text-right">
              <p className="text-sm font-medium text-slate-900">{user?.name}</p>
              <p className="text-xs text-slate-500">
                {organization?.name} · {user?.role}
              </p>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
            >
              Log out
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-5xl w-full mx-auto px-4 sm:px-6 py-8">
        <Outlet />
      </main>
    </div>
  )
}
