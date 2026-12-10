import { useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { findNavItem, icons, navGroups } from './navConfig'

function SidebarContent({ onNavigate, onLogout }) {
  const location = useLocation()
  // Opening the agent remembers this page so its "Back" button returns here.
  const returnState = { from: `${location.pathname}${location.search}` }
  const navLinkClass = ({ isActive }) =>
    `group flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
      isActive
        ? 'bg-indigo-600 text-white shadow-sm'
        : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
    }`

  return (
    <>
      <div className="flex h-16 shrink-0 items-center gap-2.5 border-b border-slate-200 px-5">
        <span className="grid h-8 w-8 place-items-center rounded-lg bg-indigo-600 text-sm font-bold text-white">M</span>
        <div className="leading-tight">
          <Link to="/dashboard" onClick={onNavigate} className="block text-base font-bold text-slate-900">
            Mentora
          </Link>
          <p className="text-[11px] text-slate-500">Coaching institute manager</p>
        </div>
      </div>

      <nav aria-label="Main" className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {navGroups.map((group) => (
          <div key={group.label}>
            <p className="px-3 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              {group.label}
            </p>
            <div className="space-y-0.5">
              {group.items.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  state={item.to === '/ai' ? returnState : undefined}
                  className={navLinkClass}
                  title={item.hint}
                  onClick={onNavigate}
                >
                  {icons[item.icon]}
                  <span className="truncate">{item.label}</span>
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </nav>

      <div className="shrink-0 border-t border-slate-200 p-3">
        <button
          type="button"
          onClick={onLogout}
          className="w-full cursor-pointer rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          Log out
        </button>
      </div>
    </>
  )
}

export function AppLayout() {
  const { logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)
  const current = findNavItem(location.pathname)

  const handleLogout = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  const sidebarProps = {
    onNavigate: () => setMenuOpen(false),
    onLogout: handleLogout,
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-60 flex-col border-r border-slate-200 bg-white md:flex">
        <SidebarContent {...sidebarProps} />
      </aside>

      {/* Mobile drawer */}
      {menuOpen ? (
        <div className="fixed inset-0 z-40 md:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <button
            type="button"
            aria-label="Close menu"
            className="absolute inset-0 bg-slate-900/40"
            onClick={() => setMenuOpen(false)}
          />
          <aside className="relative flex h-full w-72 max-w-[85%] flex-col bg-white shadow-xl">
            <button
              type="button"
              aria-label="Close menu"
              onClick={() => setMenuOpen(false)}
              className="absolute right-3 top-4 rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
            >
              {icons.close}
            </button>
            <SidebarContent {...sidebarProps} />
          </aside>
        </div>
      ) : null}

      <div className="md:pl-60">
        {/* Top bar: tells the user where they are and what this page is for */}
        <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-slate-200 bg-white/90 px-4 backdrop-blur sm:px-6">
          <button
            type="button"
            aria-label="Open menu"
            onClick={() => setMenuOpen(true)}
            className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 md:hidden"
          >
            {icons.menu}
          </button>
          <div className="min-w-0 flex-1">
            {current ? (
              <>
                <p className="truncate text-xs font-medium text-slate-500">
                  {current.group.label} <span className="text-slate-300">/</span>{' '}
                  <span className="text-slate-700">{current.item.label}</span>
                </p>
                <p className="hidden truncate text-sm text-slate-600 sm:block">{current.item.hint}</p>
              </>
            ) : (
              <p className="text-sm font-semibold text-slate-900">Mentora</p>
            )}
          </div>
          <Link
            to="/ai"
            state={{ from: `${location.pathname}${location.search}` }}
            className="hidden items-center gap-2 rounded-lg bg-indigo-50 px-3 py-2 text-sm font-semibold text-indigo-700 hover:bg-indigo-100 sm:inline-flex"
          >
            {icons.agent}
            Ask Mentora Agent
          </Link>
        </header>

        <main className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6 sm:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
