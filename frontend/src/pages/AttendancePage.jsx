import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'
import { localDateString } from '../lib/format'

export function AttendancePage() {
  const { token } = useAuth()
  const [searchParams] = useSearchParams()
  const [batches, setBatches] = useState([])
  const [batchId, setBatchId] = useState(searchParams.get('batch_id') || '')
  const [students, setStudents] = useState([])
  const [sessions, setSessions] = useState([])
  const [history, setHistory] = useState([])
  const [sessionRecords, setSessionRecords] = useState([])
  const [selectedSessionId, setSelectedSessionId] = useState('')
  const [summary, setSummary] = useState(null)
  const [sessionDate, setSessionDate] = useState(() => localDateString())
  const [topic, setTopic] = useState('')
  const [fromDate, setFromDate] = useState('')
  const [toDate, setToDate] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [markingIds, setMarkingIds] = useState([])

  const loadBatches = useCallback(async () => {
    try {
      const data = await apiRequest('/batches', { token })
      setBatches(data)
      setBatchId((current) => current || data[0]?.id || '')
    } catch (err) {
      setError(err.message || 'Failed to load batches.')
    }
  }, [token])

  const loadSessions = useCallback(async () => {
    const params = new URLSearchParams()
    if (batchId) params.set('batch_id', batchId)
    const data = await apiRequest(`/attendance/sessions${params.size ? `?${params}` : ''}`, { token })
    setSessions(data)
    setSelectedSessionId((current) => current || data[0]?.id || '')
  }, [batchId, token])

  const loadHistory = useCallback(async () => {
    const params = new URLSearchParams()
    if (batchId) params.set('batch_id', batchId)
    if (fromDate) params.set('from_date', fromDate)
    if (toDate) params.set('to_date', toDate)
    if (statusFilter) params.set('status', statusFilter)
    const query = params.toString()
    const [entries, totals] = await Promise.all([
      apiRequest(`/attendance/history${query ? `?${query}` : ''}`, { token }),
      apiRequest(`/attendance/summary${query ? `?${query}` : ''}`, { token }),
    ])
    setHistory(entries)
    setSummary(totals)
  }, [batchId, fromDate, statusFilter, toDate, token])

  const loadRoster = useCallback(async () => {
    if (!batchId) {
      setStudents([])
      return
    }
    const data = await apiRequest(`/batches/${batchId}/students`, { token })
    setStudents(data)
  }, [batchId, token])

  const loadSessionRecords = useCallback(async () => {
    if (!selectedSessionId) {
      setSessionRecords([])
      return
    }
    const data = await apiRequest(
      `/attendance/sessions/${selectedSessionId}/records`,
      { token }
    )
    setSessionRecords(data)
  }, [selectedSessionId, token])

  useEffect(() => { loadBatches() }, [loadBatches])
  useEffect(() => {
    setError('')
    Promise.all([loadSessions(), loadRoster(), loadHistory()]).catch((err) => setError(err.message || 'Failed to load attendance.'))
  }, [loadHistory, loadRoster, loadSessions])
  useEffect(() => {
    loadSessionRecords().catch((err) => setError(err.message || 'Failed to load session records.'))
  }, [loadSessionRecords])

  const createSession = async (event) => {
    event.preventDefault()
    if (!batchId) return
    setBusy(true)
    setError('')
    try {
      const session = await apiRequest('/attendance/sessions', {
        method: 'POST',
        token,
        body: { batch_id: batchId, session_date: sessionDate, topic: topic.trim() || null },
      })
      setTopic('')
      setSelectedSessionId(session.id)
      await Promise.all([loadSessions(), loadHistory()])
    } catch (err) {
      setError(err.message || 'Failed to create attendance session.')
    } finally {
      setBusy(false)
    }
  }

  const saveMark = async (studentId, status) => {
    const existing = sessionRecords.find((entry) => entry.student_id === studentId)
    const saved = await apiRequest(
      existing
        ? `/attendance/sessions/${selectedSessionId}/records/${studentId}`
        : `/attendance/sessions/${selectedSessionId}/records`,
      {
        method: existing ? 'PATCH' : 'POST',
        token,
        body: existing ? { status } : { student_id: studentId, status },
      }
    )
    // Show the mark immediately instead of waiting for a full reload.
    setSessionRecords((current) => [
      ...current.filter((entry) => entry.student_id !== studentId),
      saved,
    ])
  }

  const refreshAfterMarking = () =>
    Promise.all([loadSessions(), loadHistory(), loadSessionRecords()]).catch((err) =>
      setError(err.message || 'Failed to refresh attendance.')
    )

  const markAttendance = async (studentId, status) => {
    if (!selectedSessionId || markingIds.includes(studentId)) return
    setError('')
    setMarkingIds((current) => [...current, studentId])
    try {
      await saveMark(studentId, status)
      await refreshAfterMarking()
    } catch (err) {
      setError(err.message || 'Failed to record attendance.')
    } finally {
      setMarkingIds((current) => current.filter((id) => id !== studentId))
    }
  }

  const markRemainingPresent = async () => {
    const unmarked = students.filter(
      (student) => !sessionRecords.some((entry) => entry.student_id === student.id)
    )
    if (!selectedSessionId || unmarked.length === 0) return
    setError('')
    setBusy(true)
    try {
      for (const student of unmarked) {
        await saveMark(student.id, 'Present')
      }
    } catch (err) {
      setError(err.message || 'Failed to record attendance.')
    } finally {
      await refreshAfterMarking()
      setBusy(false)
    }
  }

  const currentSessionMarks = sessionRecords.reduce(
    (current, entry) => ({ ...current, [entry.student_id]: entry.status }),
    {}
  )

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Attendance</h1>
        <p className="text-sm text-slate-600">Create class sessions, mark attendance, and review history.</p>
      </div>
      {error ? <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div> : null}

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="text-sm font-medium text-slate-700">Batch
            <select value={batchId} onChange={(event) => { setBatchId(event.target.value); setSelectedSessionId('') }} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2">
              <option value="">Select a batch</option>
              {batches.map((batch) => <option key={batch.id} value={batch.id}>{batch.name}</option>)}
            </select>
          </label>
          <form onSubmit={createSession} className="grid gap-3 sm:grid-cols-2">
            <label className="text-sm font-medium text-slate-700">Session date
              <input type="date" required value={sessionDate} onChange={(event) => setSessionDate(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
            </label>
            <label className="text-sm font-medium text-slate-700">Topic (optional)
              <input value={topic} onChange={(event) => setTopic(event.target.value)} placeholder="Class topic" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
            </label>
            <button disabled={!batchId || busy} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50 sm:col-span-2">{busy ? 'Creating...' : 'Create session'}</button>
          </form>
        </div>

        <label className="block text-sm font-medium text-slate-700">Attendance session
          <select value={selectedSessionId} onChange={(event) => setSelectedSessionId(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2">
            <option value="">Select a session</option>
            {sessions.map((session) => <option key={session.id} value={session.id}>{session.session_date} · {session.topic || session.batch_name}</option>)}
          </select>
        </label>

        {selectedSessionId && students.length > 0 ? (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-600">
            <span>
              {Object.keys(currentSessionMarks).length} of {students.length} students marked
            </span>
            <button
              type="button"
              onClick={markRemainingPresent}
              disabled={busy || Object.keys(currentSessionMarks).length >= students.length}
              className="rounded-lg border border-emerald-300 bg-white px-3 py-1.5 text-xs font-semibold text-emerald-700 hover:bg-emerald-50 disabled:opacity-50"
            >
              Mark remaining present
            </button>
          </div>
        ) : null}

        {selectedSessionId ? (
          <div className="divide-y divide-slate-100">
            {students.map((student) => (
              <div key={student.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div>
                  <p className="text-sm font-medium text-slate-900">{student.student_name}</p>
                  <p className="text-xs text-slate-500">{currentSessionMarks[student.id] || 'Not marked'}</p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {['Present', 'Absent', 'Late'].map((status) => (
                    <button key={status} type="button" disabled={busy || markingIds.includes(student.id)} onClick={() => markAttendance(student.id, status)} className={`rounded-lg border px-3 py-1.5 text-xs font-semibold ${currentSessionMarks[student.id] === status ? 'border-indigo-600 bg-indigo-50 text-indigo-700' : 'border-slate-300 text-slate-700 hover:bg-slate-50'}`}>{status}</button>
                  ))}
                </div>
              </div>
            ))}
            {students.length === 0 ? <p className="py-3 text-sm text-slate-500">Assign students to this batch before marking attendance.</p> : null}
          </div>
        ) : null}
      </section>

      <section className="space-y-4">
        <div>
          <h2 className="text-xl font-semibold text-slate-900">Attendance history</h2>
          <p className="text-sm text-slate-600">Late arrivals count as attended in the percentage summary.</p>
        </div>
        {summary ? (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {[
              ['Sessions', summary.total_sessions],
              ['Marked', summary.marked_entries],
              ['Present', summary.present_count],
              ['Absent', summary.absent_count],
              ['Late', summary.late_count],
              ['Attendance', `${summary.attendance_percentage}%`],
            ].map(([label, value]) => <div key={label} className="rounded-xl border border-slate-200 bg-white p-4"><p className="text-xs text-slate-500">{label}</p><p className="mt-1 text-lg font-bold text-slate-900">{value}</p></div>)}
          </div>
        ) : null}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <label className="text-xs font-medium text-slate-600">Filter batch
            <select value={batchId} onChange={(event) => { setBatchId(event.target.value); setSelectedSessionId('') }} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"><option value="">All batches</option>{batches.map((batch) => <option key={batch.id} value={batch.id}>{batch.name}</option>)}</select>
          </label>
          <label className="text-xs font-medium text-slate-600">From
            <input type="date" value={fromDate} onChange={(event) => setFromDate(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </label>
          <label className="text-xs font-medium text-slate-600">To
            <input type="date" value={toDate} onChange={(event) => setToDate(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </label>
          <label className="text-xs font-medium text-slate-600">Status
            <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"><option value="">All statuses</option>{['Present', 'Absent', 'Late'].map((status) => <option key={status}>{status}</option>)}</select>
          </label>
        </div>
        <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-4 py-3">Date</th><th className="px-4 py-3">Student</th><th className="px-4 py-3">Batch</th><th className="px-4 py-3">Status</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {history.map((entry) => <tr key={entry.id}><td className="px-4 py-3">{entry.session_date}</td><td className="px-4 py-3 font-medium">{entry.student_name}</td><td className="px-4 py-3">{entry.batch_name}</td><td className="px-4 py-3">{entry.status}</td></tr>)}
              {history.length === 0 ? <tr><td colSpan="4" className="px-4 py-6 text-center text-slate-500">No attendance records match these filters.</td></tr> : null}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}
