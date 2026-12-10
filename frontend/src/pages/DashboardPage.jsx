import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'
import { localDateString, monthStartString } from '../lib/format'
import { GettingStarted } from '../components/GettingStarted'

// Local dates (toISOString() is UTC and shows yesterday in IST before 5:30 AM).
const today = localDateString()
const monthStart = monthStartString()

function MetricSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading organization analytics" className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {Array.from({ length: 8 }).map((_, index) => (
          <div key={index} className="animate-pulse rounded-2xl border border-slate-200 bg-white p-5">
            <div className="h-3 w-24 rounded bg-slate-200" />
            <div className="mt-3 h-7 w-20 rounded bg-slate-200" />
            <div className="mt-4 h-4 w-32 rounded-full bg-slate-100" />
          </div>
        ))}
      </div>
      <p className="text-center text-sm text-slate-500">Loading organization analytics…</p>
    </div>
  )
}

function SectionLabel({ children }) {
  return <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">{children}</h2>
}

function MetricCard({ label, value, detail, accent = 'indigo' }) {
  const accentClasses = {
    indigo: 'text-indigo-700 bg-indigo-50',
    emerald: 'text-emerald-700 bg-emerald-50',
    amber: 'text-amber-700 bg-amber-50',
    sky: 'text-sky-700 bg-sky-50',
  }

  return (
    <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-2 text-3xl font-bold tracking-tight text-slate-900">{value}</p>
      <p className={`mt-3 inline-flex rounded-full px-2.5 py-1 text-xs font-medium ${accentClasses[accent]}`}>
        {detail}
      </p>
    </article>
  )
}

export function DashboardPage() {
  const { user, organization, token } = useAuth()
  const [filters, setFilters] = useState({ from_date: monthStart, to_date: today })
  const [appliedFilters, setAppliedFilters] = useState({ from_date: monthStart, to_date: today })
  const [metrics, setMetrics] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const currency = organization?.settings?.currency || 'INR'

  useEffect(() => {
    const params = new URLSearchParams()
    if (appliedFilters.from_date) params.set('from_date', appliedFilters.from_date)
    if (appliedFilters.to_date) params.set('to_date', appliedFilters.to_date)
    let active = true
    apiRequest(`/analytics/dashboard?${params.toString()}`, { token })
      .then((data) => {
        if (active) {
          setMetrics(data)
          setError('')
        }
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load dashboard analytics.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [appliedFilters, token])

  useEffect(() => {
    const refreshDashboard = () =>
      setAppliedFilters((current) => ({ ...current }))
    window.addEventListener('mentora:dashboard-updated', refreshDashboard)
    return () =>
      window.removeEventListener('mentora:dashboard-updated', refreshDashboard)
  }, [])

  const updateFilter = (key, value) =>
    setFilters((current) => ({ ...current, [key]: value }))
  const money = (value) => `${currency} ${Number(value || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
  const attendance = metrics?.attendance
  const attendanceTotal = attendance?.marked_entries || 0
  const attendanceSegments = [
    { label: 'Present', count: attendance?.present_count || 0, color: 'bg-emerald-500' },
    { label: 'Late', count: attendance?.late_count || 0, color: 'bg-amber-400' },
    { label: 'Absent', count: attendance?.absent_count || 0, color: 'bg-rose-500' },
  ]

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Welcome back, {user?.name?.split(' ')[0] || 'there'}</h1>
          <p className="mt-1 text-sm text-slate-600">
            Here’s how {organization?.name || 'your institute'} is doing. Pick a date range to change the numbers below.
          </p>
        </div>
        <Link to="/reports" className="rounded-lg bg-indigo-50 px-3 py-2 text-sm font-semibold text-indigo-700 hover:bg-indigo-100">
          Open reports
        </Link>
      </header>

      <GettingStarted />

      <form
        onSubmit={(event) => {
          event.preventDefault()
          if (filters.from_date && filters.to_date && filters.from_date > filters.to_date) {
            setError('Start date cannot be after end date.')
            return
          }
          setError('')
          setLoading(true)
          setAppliedFilters(filters)
        }}
        className="flex flex-wrap items-end gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
      >
        <label className="text-sm font-medium text-slate-700">From
          <input type="date" value={filters.from_date} onChange={(event) => updateFilter('from_date', event.target.value)} className="mt-1 block rounded-lg border border-slate-300 px-3 py-2" />
        </label>
        <label className="text-sm font-medium text-slate-700">To
          <input type="date" value={filters.to_date} onChange={(event) => updateFilter('to_date', event.target.value)} className="mt-1 block rounded-lg border border-slate-300 px-3 py-2" />
        </label>
        <button disabled={loading} className="cursor-pointer rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50">{loading ? 'Loading…' : 'Apply date range'}</button>
        <p className="basis-full text-xs text-slate-500">Activity, inquiries, admissions, trials, attendance, and revenue use this inclusive period. Student and outstanding-fee totals are current snapshots.</p>
      </form>

      {error ? <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div> : null}
      {loading && !metrics ? <MetricSkeleton /> : null}

      {metrics ? (
        <>
          <div className="grid gap-6 lg:grid-cols-3">
            <section aria-label="Admissions metrics" className="space-y-3">
              <SectionLabel>Admissions</SectionLabel>
              <div className="grid gap-4">
                <MetricCard label="New inquiries" value={metrics.new_inquiries} detail="Created in selected period" accent="sky" />
                <MetricCard
                  label="Admission conversion"
                  value={`${metrics.admission_conversion_rate.toFixed(2)}%`}
                  detail={`${metrics.admission_conversion_numerator} currently Enrolled / ${metrics.admission_conversion_denominator} leads created in range`}
                />
                <MetricCard label="Upcoming trials" value={metrics.upcoming_trial_count} detail="Scheduled from today through period end" accent="amber" />
              </div>
            </section>
            <section aria-label="Teaching metrics" className="space-y-3">
              <SectionLabel>Teaching</SectionLabel>
              <div className="grid gap-4">
                <MetricCard label="Active students" value={metrics.active_students} detail="Current active roster" accent="emerald" />
                <MetricCard label="Attendance" value={`${attendance?.attendance_percentage.toFixed(2) || '0.00'}%`} detail={`${attendance?.sessions || 0} sessions · ${attendanceTotal} marked`} accent="sky" />
              </div>
            </section>
            <section aria-label="Fee metrics" className="space-y-3">
              <SectionLabel>Fees</SectionLabel>
              <div className="grid gap-4">
                <MetricCard label="Collected revenue" value={money(metrics.collected_revenue)} detail="Net receipts in selected period" accent="emerald" />
                <MetricCard label="Outstanding fees" value={money(metrics.outstanding_fees)} detail="Current open balance" accent="amber" />
              </div>
            </section>
          </div>

          <div className="grid gap-6 xl:grid-cols-2">
            <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <h2 className="text-lg font-semibold text-slate-900">Attendance overview</h2>
                  <p className="text-sm text-slate-500">Present and Late count as attended.</p>
                </div>
                <Link to="/attendance" className="text-sm font-semibold text-indigo-700 hover:underline">View attendance</Link>
              </div>
              <div className="flex h-4 overflow-hidden rounded-full bg-slate-100" aria-label="Attendance distribution">
                {attendanceSegments.map((segment) => (
                  <div
                    key={segment.label}
                    className={segment.color}
                    style={{ width: `${attendanceTotal ? (segment.count / attendanceTotal) * 100 : 0}%` }}
                    title={`${segment.label}: ${segment.count}`}
                  />
                ))}
              </div>
              <div className="grid grid-cols-3 gap-3">
                {attendanceSegments.map((segment) => (
                  <div key={segment.label} className="rounded-xl bg-slate-50 p-3">
                    <p className="text-xs text-slate-500">{segment.label}</p>
                    <p className="mt-1 text-xl font-bold text-slate-900">{segment.count}</p>
                  </div>
                ))}
              </div>
            </section>

            <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold text-slate-900">Upcoming trials</h2>
                  <p className="text-sm text-slate-500">Next scheduled sessions within the selected range.</p>
                </div>
                <Link to="/trials" className="text-sm font-semibold text-indigo-700 hover:underline">All trials</Link>
              </div>
              <div className="divide-y divide-slate-100">
                {metrics.upcoming_trials.map((trial) => (
                  <div key={trial.id} className="flex flex-wrap justify-between gap-2 py-3">
                    <div><p className="font-medium text-slate-900">{trial.student_name}</p><p className="text-sm text-slate-500">{trial.subject} · {trial.batch}</p></div>
                    <div className="text-right text-sm"><p className="font-semibold text-slate-800">{trial.scheduled_date} · {trial.scheduled_time}</p><p className="text-slate-500">{trial.assigned_tutor}</p></div>
                  </div>
                ))}
                {metrics.upcoming_trials.length === 0 ? <p className="py-6 text-center text-sm text-slate-500">No upcoming trials in this date range.</p> : null}
              </div>
            </section>

            <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm xl:col-span-2">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold text-slate-900">Recent activity</h2>
                  <p className="text-sm text-slate-500">Latest organization activity in the selected period.</p>
                </div>
                <Link to="/pipeline" className="text-sm font-semibold text-indigo-700 hover:underline">Open pipeline</Link>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                {metrics.recent_activities.map((activity) => (
                  <article key={activity.id} className="rounded-xl border border-slate-100 bg-slate-50 p-4">
                    <div className="flex items-start justify-between gap-3">
                      <p className="font-medium text-slate-900">{activity.title}</p>
                      <span className="shrink-0 rounded-full bg-white px-2 py-1 text-xs capitalize text-slate-500">{activity.type.replace('_', ' ')}</span>
                    </div>
                    {activity.description ? <p className="mt-1 line-clamp-2 text-sm text-slate-600">{activity.description}</p> : null}
                    <p className="mt-3 text-xs text-slate-500">{activity.created_by_name} · {new Date(activity.created_at).toLocaleString()}</p>
                  </article>
                ))}
                {metrics.recent_activities.length === 0 ? <p className="py-6 text-center text-sm text-slate-500 sm:col-span-2">No recent activities in this date range.</p> : null}
              </div>
            </section>
          </div>
        </>
      ) : null}
    </div>
  )
}
