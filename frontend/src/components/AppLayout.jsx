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
    `block w-full px-3 py-2 rounded-lg text-sm font-medium transition ${
      isActive
        ? 'bg-indigo-50 text-indigo-700'
        : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
    }`

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 md:flex">
      <aside className="w-full border-b border-slate-200 bg-white md:fixed md:inset-y-0 md:left-0 md:flex md:w-56 md:flex-col md:border-b-0 md:border-r">
        <div className="flex h-16 items-center border-b border-slate-200 px-4">
          <Link to="/dashboard" className="text-lg font-bold text-indigo-600">
            Mentora
          </Link>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-3 py-2 md:flex-1 md:flex-col md:overflow-y-auto md:overflow-x-hidden">
          <NavLink to="/ai" className={navLinkClass}>
            Mentora Agent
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
          <NavLink to="/notifications" className={navLinkClass}>
            Notifications
          </NavLink>
          <NavLink to="/settings/organization" className={navLinkClass}>
            Organization
          </NavLink>
        </nav>
        <div className="hidden border-t border-slate-200 p-3 md:block">
          <div className="mb-3 flex items-center justify-between gap-2">
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-slate-900">{user?.name}</p>
              <p className="truncate text-xs text-slate-500">
                {organization?.name} · {user?.role}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
          >
            Log out
          </button>
        </div>
      </aside>

      <main className="flex-1 px-4 py-8 sm:px-6 md:ml-56">
        <Outlet />
      </main>
    </div>
  )
}
