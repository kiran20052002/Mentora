import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'
import { useDebouncedValue } from '../lib/useDebouncedValue'

const LIFECYCLE_STATUSES = ['Active', 'Paused', 'Discontinued', 'Completed']
const STATUS_STYLES = {
  Active: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  Paused: 'border-amber-200 bg-amber-50 text-amber-700',
  Discontinued: 'border-rose-200 bg-rose-50 text-rose-700',
  Completed: 'border-slate-200 bg-slate-100 text-slate-700',
}

export function StudentsPage() {
  const { token } = useAuth()
  const [students, setStudents] = useState([])
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [updatingId, setUpdatingId] = useState('')
  const debouncedSearch = useDebouncedValue(search.trim())

  useEffect(() => {
    // `active` drops responses that arrive after a newer search was requested.
    let active = true
    setLoading(true)
    const params = new URLSearchParams()
    if (debouncedSearch) params.set('search', debouncedSearch)
    if (statusFilter) params.set('lifecycle_status', statusFilter)
    const query = params.toString()
    apiRequest(`/students${query ? `?${query}` : ''}`, { token })
      .then((data) => {
        if (!active) return
        setStudents(data)
        setError('')
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load students.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [token, debouncedSearch, statusFilter])

  const changeStatus = async (student, nextStatus) => {
    if (nextStatus === student.lifecycle_status) return
    if (
      (nextStatus === 'Discontinued' || nextStatus === 'Completed') &&
      !window.confirm(`Mark ${student.student_name} as ${nextStatus}?`)
    ) {
      return
    }
    setUpdatingId(student.id)
    setError('')
    try {
      const updated = await apiRequest(`/students/${student.id}`, {
        method: 'PATCH',
        token,
        body: { lifecycle_status: nextStatus },
      })
      setStudents((current) =>
        current
          .map((item) => (item.id === updated.id ? updated : item))
          .filter((item) => !statusFilter || item.lifecycle_status === statusFilter)
      )
    } catch (err) {
      setError(err.message || 'Failed to update student status.')
    } finally {
      setUpdatingId('')
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Enrolled Students</h1>
        <p className="text-sm text-slate-600">
          Students converted from qualified and trial leads ({students.length} shown).
        </p>
      </div>

      {error ? (
        <div role="alert" className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      ) : null}

      <div className="flex flex-wrap gap-3">
        <input
          type="search"
          aria-label="Search students"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search student, grade, or subject..."
          className="w-full max-w-md flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        />
        <select
          aria-label="Filter students by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All statuses</option>
          {LIFECYCLE_STATUSES.map((status) => (
            <option key={status} value={status}>
              {status}
            </option>
          ))}
        </select>
      </div>

      <div className="overflow-x-auto rounded-2xl bg-white shadow-sm border border-slate-200">
        {loading ? (
          <p className="p-6 text-sm text-slate-500">Loading students...</p>
        ) : students.length === 0 ? (
          <p className="p-6 text-sm text-slate-500">
            {debouncedSearch || statusFilter
              ? 'No students match these filters.'
              : 'No enrolled students yet. Convert a Qualified or Trial lead to enroll a student.'}
          </p>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Student</th>
                <th className="px-4 py-3">Parent Contact</th>
                <th className="px-4 py-3">Grade & Subject</th>
                <th className="px-4 py-3">Batch</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Links</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {students.map((student) => (
                <tr key={student.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium text-slate-900">
                    {student.student_name}
                  </td>
                  <td className="px-4 py-3 text-indigo-600">
                    <Link to={`/contacts/${student.contact_id}`} className="hover:underline">
                      {student.contact_name || 'View Contact'}
                    </Link>
                    {student.contact_phone ? (
                      <div className="text-xs text-slate-500">{student.contact_phone}</div>
                    ) : null}
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    {student.grade} · {student.subject}
                  </td>
                  <td className="px-4 py-3 text-slate-600">{student.batch || '—'}</td>
                  <td className="px-4 py-3">
                    <select
                      aria-label={`Status of ${student.student_name}`}
                      value={student.lifecycle_status}
                      disabled={updatingId === student.id}
                      onChange={(e) => changeStatus(student, e.target.value)}
                      className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold disabled:opacity-60 ${
                        STATUS_STYLES[student.lifecycle_status] || ''
                      }`}
                    >
                      {LIFECYCLE_STATUSES.map((status) => (
                        <option key={status} value={status}>
                          {status}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-3 text-xs font-semibold text-indigo-600">
                      <Link to={`/leads/${student.lead_id}`} className="hover:underline">
                        Lead
                      </Link>
                      <Link to={`/students/${student.id}/fees`} className="hover:underline">
                        Fees
                      </Link>
                      <Link to={`/academics?student_id=${student.id}`} className="hover:underline">
                        Performance
                      </Link>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
