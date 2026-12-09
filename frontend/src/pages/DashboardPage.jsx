import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

export function DashboardPage() {
  const { user, organization } = useAuth()

  return (
    <div className="space-y-6">
      <div className="rounded-2xl bg-white p-6 shadow-sm border border-slate-200">
        <h1 className="text-2xl font-bold text-slate-900">
          Welcome back, {user?.name}
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          You are signed in as <span className="font-medium">{user?.role}</span> of{' '}
          <span className="font-medium">{organization?.name}</span>.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-xl bg-white p-5 shadow-sm border border-slate-200 space-y-2">
          <h2 className="text-sm font-semibold text-slate-500 uppercase tracking-wide">
            Organization Isolation
          </h2>
          <p className="text-lg font-semibold text-slate-900">{organization?.name}</p>
          <p className="text-xs text-slate-500 font-mono">ID: {organization?.id}</p>
        </div>

        <div className="rounded-xl bg-white p-5 shadow-sm border border-slate-200 flex flex-col justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-500 uppercase tracking-wide">
              Workspace Settings
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Timezone: {organization?.settings?.timezone || 'UTC'} · Currency:{' '}
              {organization?.settings?.currency || 'INR'}
            </p>
          </div>
          <Link
            to="/settings/organization"
            className="inline-flex items-center justify-center rounded-lg bg-indigo-50 px-3 py-2 text-sm font-semibold text-indigo-700 hover:bg-indigo-100 w-fit"
          >
            Manage organization settings
          </Link>
        </div>
      </div>
    </div>
  )
}
