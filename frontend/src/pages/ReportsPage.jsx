import { useEffect, useMemo, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { apiRequest, downloadAnalyticsCsv } from '../lib/api'

const today = new Date().toISOString().slice(0, 10)
const monthStart = `${today.slice(0, 7)}-01`
const reportOptions = [
  { value: 'lead_sources', label: 'Lead source conversion' },
  { value: 'fees', label: 'Fee collection' },
  { value: 'attendance', label: 'Attendance' },
  { value: 'academics', label: 'Academic performance' },
]

function BarChart({ rows, valueLabel }) {
  const maximum = rows.reduce(
    (current, row) => Math.max(current, Math.abs(Number(row.value || 0))),
    1
  )
  if (!rows.length) {
    return <p className="py-6 text-center text-sm text-slate-500">No chart data for the selected filters.</p>
  }

  return (
    <div className="space-y-3">
      {rows.map((row, index) => {
        const numericValue = Number(row.value || 0)
        const width = Math.max(0, (Math.abs(numericValue) / maximum) * 100)
        return (
          <div key={`${row.label}-${index}`} className="grid grid-cols-[minmax(90px,1fr)_3fr_auto] items-center gap-3 text-sm">
            <span className="truncate text-slate-600" title={row.label}>{row.label}</span>
            <div className="h-3 overflow-hidden rounded-full bg-slate-100">
              <div
                className={`h-full rounded-full ${numericValue < 0 ? 'bg-rose-500' : 'bg-indigo-500'}`}
                style={{ width: `${width}%` }}
              />
            </div>
            <span className="min-w-16 text-right font-semibold text-slate-800">
              {numericValue.toFixed(valueLabel === 'count' ? 0 : 2)}{row.conversion_rate !== undefined ? ` · ${row.conversion_rate}%` : ''}
            </span>
          </div>
        )
      })}
    </div>
  )
}

export function ReportsPage() {
  const { token } = useAuth()
  const [batches, setBatches] = useState([])
  const [filters, setFilters] = useState({
    report_type: 'lead_sources',
    from_date: monthStart,
    to_date: today,
    batch_id: '',
    subject: '',
    lead_source: '',
  })
  const [applied, setApplied] = useState(filters)
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(true)
  const [exporting, setExporting] = useState(false)
  const [error, setError] = useState('')

  const params = useMemo(() => {
    const query = new URLSearchParams()
    Object.entries(applied).forEach(([key, value]) => {
      if (key !== 'report_type' && value) query.set(key, value)
    })
    return query.toString()
  }, [applied])
  const reportPath = `/analytics/reports/${applied.report_type}${params ? `?${params}` : ''}`

  useEffect(() => {
    let active = true
    Promise.all([
      apiRequest('/batches', { token }),
      apiRequest(reportPath, { token }),
    ])
      .then(([batchData, reportData]) => {
        if (!active) return
        setBatches(batchData)
        setReport(reportData)
        setError('')
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load analytics report.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [reportPath, token])

  const updateFilter = (key, value) =>
    setFilters((current) => ({ ...current, [key]: value }))
  const subjects = [...new Set(batches.map((batch) => batch.subject))].sort()

  const applyFilters = (event) => {
    event.preventDefault()
    if (filters.from_date && filters.to_date && filters.from_date > filters.to_date) {
      setError('Start date cannot be after end date.')
      return
    }
    setError('')
    setLoading(true)
    setApplied({ ...filters, subject: filters.subject.trim() })
  }

  const exportCsv = async () => {
    setExporting(true)
    setError('')
    try {
      const path = `/analytics/reports/${applied.report_type}/csv${params ? `?${params}` : ''}`
      await downloadAnalyticsCsv(path, token)
    } catch (err) {
      setError(err.message || 'Failed to export report.')
    } finally {
      setExporting(false)
    }
  }

  const selectedLabel = reportOptions.find((option) => option.value === applied.report_type)?.label

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold text-slate-900">Reports & Analytics</h1>
        <p className="mt-1 text-sm text-slate-600">Explore organization-scoped admissions, collections, attendance, and academic outcomes.</p>
      </header>

      <form onSubmit={applyFilters} className="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:grid-cols-2 lg:grid-cols-3">
        <label className="text-sm font-medium text-slate-700">Report
          <select value={filters.report_type} onChange={(event) => updateFilter('report_type', event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2">
            {reportOptions.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
          </select>
        </label>
        <label className="text-sm font-medium text-slate-700">From date
          <input type="date" value={filters.from_date} onChange={(event) => updateFilter('from_date', event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
        </label>
        <label className="text-sm font-medium text-slate-700">To date
          <input type="date" value={filters.to_date} onChange={(event) => updateFilter('to_date', event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
        </label>
        <label className="text-sm font-medium text-slate-700">Batch
          <select value={filters.batch_id} onChange={(event) => updateFilter('batch_id', event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2">
            <option value="">All batches</option>
            {batches.map((batch) => <option key={batch.id} value={batch.id}>{batch.name}</option>)}
          </select>
        </label>
        <label className="text-sm font-medium text-slate-700">Subject
          <select value={filters.subject} onChange={(event) => updateFilter('subject', event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2">
            <option value="">All subjects</option>
            {subjects.map((subject) => <option key={subject} value={subject}>{subject}</option>)}
          </select>
        </label>
        <label className="text-sm font-medium text-slate-700">Lead source
          <select value={filters.lead_source} onChange={(event) => updateFilter('lead_source', event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2">
            <option value="">All sources</option>
            <option value="website">Website</option>
            <option value="referral">Referral</option>
            <option value="walk_in">Walk-in</option>
            <option value="social_media">Social media</option>
            <option value="phone">Phone</option>
            <option value="other">Other</option>
          </select>
        </label>
        <div className="flex items-end gap-2 sm:col-span-2 lg:col-span-3">
          <button disabled={loading} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">Apply filters</button>
          <button type="button" disabled={!report || loading || exporting} onClick={exportCsv} className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 disabled:opacity-50">{exporting ? 'Exporting...' : 'Export CSV'}</button>
        </div>
      </form>

      {error ? <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div> : null}
      {loading && !report ? <p className="rounded-xl bg-white p-5 text-sm text-slate-500">Loading report...</p> : null}

      {report ? (
        <>
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <h2 className="text-lg font-semibold text-slate-900">{selectedLabel}</h2>
                <p className="mt-1 max-w-3xl text-sm text-slate-600">{report.description}</p>
              </div>
              <p className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600">{report.rows.length} rows</p>
            </div>
            <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {Object.entries(report.metrics).map(([key, value]) => (
                <article key={key} className="rounded-xl bg-slate-50 p-4">
                  <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{key.replaceAll('_', ' ')}</p>
                  <p className="mt-1 text-xl font-bold text-slate-900">{key.includes('rate') || key.includes('percentage') ? `${Number(value).toFixed(2)}%` : Number.isInteger(value) ? value : Number(value).toFixed(2)}</p>
                </article>
              ))}
            </div>
          </section>

          <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div>
              <h2 className="text-lg font-semibold text-slate-900">Report visualization</h2>
              <p className="text-sm text-slate-500">Chart values are aggregated by the backend for the selected filters.</p>
            </div>
            <BarChart rows={report.chart_rows} valueLabel={applied.report_type === 'lead_sources' ? 'count' : 'value'} />
          </section>

          <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
            <div className="border-b border-slate-200 px-5 py-4">
              <h2 className="text-lg font-semibold text-slate-900">Filtered report data</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500"><tr>{report.columns.map((column) => <th key={column} className="whitespace-nowrap px-4 py-3">{column.replaceAll('_', ' ')}</th>)}</tr></thead>
                <tbody className="divide-y divide-slate-100">
                  {report.rows.map((row, index) => (
                    <tr key={`${report.report_type}-${index}`} className="hover:bg-slate-50">
                      {report.columns.map((column) => <td key={column} className="whitespace-nowrap px-4 py-3">{typeof row[column] === 'number' && !Number.isInteger(row[column]) ? row[column].toFixed(2) : row[column] ?? '—'}</td>)}
                    </tr>
                  ))}
                  {report.rows.length === 0 ? <tr><td colSpan={report.columns.length} className="px-4 py-8 text-center text-slate-500">No records match these filters.</td></tr> : null}
                </tbody>
              </table>
            </div>
          </section>
        </>
      ) : null}
    </div>
  )
}
