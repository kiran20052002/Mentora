import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'

export function StudentsPage() {
  const { token } = useAuth()
  const [students, setStudents] = useState([])
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const fetchStudents = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const params = new URLSearchParams()
      if (search.trim()) params.set('search', search.trim())
      const query = params.toString()
      const data = await apiRequest(`/students${query ? `?${query}` : ''}`, {
        token,
      })
      setStudents(data)
    } catch (err) {
      setError(err.message || 'Failed to load students.')
    } finally {
      setLoading(false)
    }
  }, [token, search])

  useEffect(() => {
    fetchStudents()
  }, [fetchStudents])

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Enrolled Students</h1>
        <p className="text-sm text-slate-600">
          Active students converted from qualified and trial leads.
        </p>
      </div>

      {error ? (
        <div role="alert" className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      ) : null}

      <div>
        <input
          type="search"
          aria-label="Search students"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search student, grade, or subject..."
          className="w-full max-w-md rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        />
      </div>

      <div className="overflow-x-auto rounded-2xl bg-white shadow-sm border border-slate-200">
        {loading ? (
          <p className="p-6 text-sm text-slate-500">Loading students...</p>
        ) : students.length === 0 ? (
          <p className="p-6 text-sm text-slate-500">
            No enrolled students yet. Convert a Qualified or Trial lead to enroll a student.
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
                <th className="px-4 py-3">Source Lead</th>
                <th className="px-4 py-3">Fees</th>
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
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    {student.grade} · {student.subject}
                  </td>
                  <td className="px-4 py-3 text-slate-600">{student.batch || '—'}</td>
                  <td className="px-4 py-3">
                    <span className="inline-flex rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
                      {student.lifecycle_status}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <Link
                      to={`/leads/${student.lead_id}`}
                      className="text-xs font-semibold text-indigo-600 hover:underline"
                    >
                      View lead
                    </Link>
                  </td>
                  <td className="px-4 py-3">
                    <Link
                      to={`/students/${student.id}/fees`}
                      className="text-xs font-semibold text-indigo-600 hover:underline"
                    >
                      View fees
                    </Link>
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
