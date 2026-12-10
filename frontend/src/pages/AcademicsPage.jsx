import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'

export function AcademicsPage() {
  const { token } = useAuth()
  const [searchParams] = useSearchParams()
  const [batches, setBatches] = useState([])
  const [students, setStudents] = useState([])
  const [tests, setTests] = useState([])
  const [selectedTestId, setSelectedTestId] = useState('')
  const [selectedStudentId, setSelectedStudentId] = useState(
    () => searchParams.get('student_id') || ''
  )
  const [roster, setRoster] = useState([])
  const [results, setResults] = useState([])
  const [performance, setPerformance] = useState(null)
  const [form, setForm] = useState({ batch_id: '', title: '', test_date: '', max_marks: '', description: '' })
  const [scores, setScores] = useState({})
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const loadInitial = useCallback(async () => {
    try {
      const [batchData, studentData, testData] = await Promise.all([
        apiRequest('/batches', { token }),
        apiRequest('/students', { token }),
        apiRequest('/tests', { token }),
      ])
      setBatches(batchData)
      setStudents(studentData)
      setTests(testData)
      setForm((current) => ({ ...current, batch_id: current.batch_id || batchData[0]?.id || '' }))
      setSelectedTestId((current) => current || testData[0]?.id || '')
      setSelectedStudentId((current) => current || studentData[0]?.id || '')
    } catch (err) {
      setError(err.message || 'Failed to load academic records.')
    }
  }, [token])

  const loadTestDetails = useCallback(async () => {
    const selectedTest = tests.find((test) => test.id === selectedTestId)
    if (!selectedTest) {
      setRoster([])
      setResults([])
      return
    }
    try {
      const [rosterData, resultData] = await Promise.all([
        apiRequest(`/batches/${selectedTest.batch_id}/students`, { token }),
        apiRequest(`/tests/${selectedTestId}/results`, { token }),
      ])
      setRoster(rosterData)
      setResults(resultData)
    } catch (err) {
      setError(err.message || 'Failed to load test roster.')
    }
  }, [selectedTestId, tests, token])

  const loadPerformance = useCallback(async () => {
    if (!selectedStudentId) {
      setPerformance(null)
      return
    }
    try {
      const data = await apiRequest(`/students/${selectedStudentId}/performance`, { token })
      setPerformance(data)
    } catch (err) {
      setError(err.message || 'Failed to load student performance.')
    }
  }, [selectedStudentId, token])

  useEffect(() => { loadInitial() }, [loadInitial])
  useEffect(() => { loadTestDetails() }, [loadTestDetails])
  useEffect(() => { loadPerformance() }, [loadPerformance])

  const createTest = async (event) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const created = await apiRequest('/tests', {
        method: 'POST',
        token,
        body: { ...form, max_marks: Number(form.max_marks) },
      })
      setTests((current) => [...current, created].sort((a, b) => b.test_date.localeCompare(a.test_date)))
      selectTest(created.id)
      setForm((current) => ({ ...current, title: '', test_date: '', max_marks: '', description: '' }))
    } catch (err) {
      setError(err.message || 'Failed to create test.')
    } finally {
      setBusy(false)
    }
  }

  const selectTest = (testId) => {
    // Unsaved marks belong to the previous test's roster; never carry them over.
    setScores({})
    setSelectedTestId(testId)
  }

  const deleteTest = async () => {
    const test = tests.find((item) => item.id === selectedTestId)
    if (!test) return
    const warning = test.result_count
      ? ` Its ${test.result_count} recorded result(s) will also be deleted.`
      : ''
    if (!window.confirm(`Delete the test "${test.title}"?${warning} This cannot be undone.`)) {
      return
    }
    setBusy(true)
    setError('')
    try {
      await apiRequest(`/tests/${test.id}`, { method: 'DELETE', token })
      const remaining = tests.filter((item) => item.id !== test.id)
      setTests(remaining)
      selectTest(remaining[0]?.id || '')
      await loadPerformance()
    } catch (err) {
      setError(err.message || 'Failed to delete test.')
    } finally {
      setBusy(false)
    }
  }

  const pendingScoreIds = Object.keys(scores).filter(
    (studentId) => scores[studentId] !== '' && scores[studentId] !== undefined
  )

  const saveAllScores = async () => {
    setBusy(true)
    for (const studentId of pendingScoreIds) {
      const saved = await saveScore(studentId, { refreshPerformance: false })
      if (!saved) break
    }
    await loadPerformance()
    setBusy(false)
  }

  const saveScore = async (studentId, { refreshPerformance = true } = {}) => {
    const value = scores[studentId]
    if (value === undefined || value === '') return false
    const existing = results.find((result) => result.student_id === studentId)
    setError('')
    try {
      const saved = await apiRequest(
        existing
          ? `/tests/${selectedTestId}/results/${studentId}`
          : `/tests/${selectedTestId}/results`,
        {
          method: existing ? 'PATCH' : 'POST',
          token,
          body: existing ? { marks: Number(value) } : { student_id: studentId, marks: Number(value) },
        }
      )
      setResults((current) => [...current.filter((result) => result.student_id !== studentId), saved])
      setScores((current) => {
        const next = { ...current }
        delete next[studentId]
        return next
      })
      setTests((current) =>
        current.map((test) =>
          test.id === selectedTestId && !existing
            ? { ...test, result_count: (test.result_count || 0) + 1 }
            : test
        )
      )
      if (refreshPerformance) await loadPerformance()
      return true
    } catch (err) {
      setError(err.message || 'Failed to save marks.')
      return false
    }
  }

  const selectedTest = tests.find((test) => test.id === selectedTestId)

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Tests & Performance</h1>
        <p className="text-sm text-slate-600">Assign assessments to batches, record marks, and track student trends.</p>
      </div>
      {error ? <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div> : null}

      <form onSubmit={createTest} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <h2 className="text-lg font-semibold text-slate-900">Assign a test</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <label className="text-sm font-medium text-slate-700">Batch
            <select required value={form.batch_id} onChange={(event) => setForm((current) => ({ ...current, batch_id: event.target.value }))} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2"><option value="">Select batch</option>{batches.map((batch) => <option key={batch.id} value={batch.id}>{batch.name}</option>)}</select>
          </label>
          <label className="text-sm font-medium text-slate-700">Test title
            <input required value={form.title} onChange={(event) => setForm((current) => ({ ...current, title: event.target.value }))} placeholder="Algebra Quiz" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
          </label>
          <label className="text-sm font-medium text-slate-700">Test date
            <input required type="date" value={form.test_date} onChange={(event) => setForm((current) => ({ ...current, test_date: event.target.value }))} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
          </label>
          <label className="text-sm font-medium text-slate-700">Maximum marks
            <input required type="number" min="0.01" step="any" value={form.max_marks} onChange={(event) => setForm((current) => ({ ...current, max_marks: event.target.value }))} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
          </label>
          <label className="text-sm font-medium text-slate-700">Description
            <input value={form.description} onChange={(event) => setForm((current) => ({ ...current, description: event.target.value }))} placeholder="Optional" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
          </label>
        </div>
        <button disabled={busy || batches.length === 0} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{busy ? 'Assigning...' : 'Assign test'}</button>
      </form>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <h2 className="text-lg font-semibold text-slate-900">Record student marks</h2>
        <label className="block text-sm font-medium text-slate-700">Test
          <select value={selectedTestId} onChange={(event) => selectTest(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2">
            <option value="">Select a test</option>
            {tests.map((test) => <option key={test.id} value={test.id}>{test.title} · {test.batch_name} · max {test.max_marks}</option>)}
          </select>
        </label>
        {selectedTest ? (
          <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-slate-600">
            <span>
              {selectedTest.test_date} · {selectedTest.batch_name}
              {selectedTest.description ? ` · ${selectedTest.description}` : ''}
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={saveAllScores}
                disabled={busy || pendingScoreIds.length === 0}
                className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-40"
              >
                Save all marks{pendingScoreIds.length ? ` (${pendingScoreIds.length})` : ''}
              </button>
              <button
                type="button"
                onClick={deleteTest}
                disabled={busy}
                className="rounded-lg border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-50 disabled:opacity-40"
              >
                Delete test
              </button>
            </div>
          </div>
        ) : null}
        {selectedTest ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-3 py-3">Student</th><th className="px-3 py-3">Marks / {selectedTest.max_marks}</th><th className="px-3 py-3">Percentage</th><th className="px-3 py-3">Action</th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {roster.map((student) => {
                  const result = results.find((item) => item.student_id === student.id)
                  return (
                    <tr key={student.id}>
                      <td className="px-3 py-3 font-medium text-slate-900">{student.student_name}</td>
                      <td className="px-3 py-3"><input aria-label={`Marks for ${student.student_name}`} type="number" min="0" max={selectedTest.max_marks} step="any" value={scores[student.id] ?? (result ? result.marks : '')} onChange={(event) => setScores((current) => ({ ...current, [student.id]: event.target.value }))} className="w-28 rounded-lg border border-slate-300 px-2 py-1.5" /></td>
                      <td className="px-3 py-3">{result ? `${result.percentage}%` : '—'}</td>
                      <td className="px-3 py-3"><button type="button" onClick={() => saveScore(student.id)} disabled={scores[student.id] === undefined || scores[student.id] === ''} className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-40">{result ? 'Update' : 'Save marks'}</button></td>
                    </tr>
                  )
                })}
                {roster.length === 0 ? <tr><td colSpan="4" className="px-3 py-6 text-center text-slate-500">No students are assigned to this test's batch.</td></tr> : null}
              </tbody>
            </table>
          </div>
        ) : <p className="text-sm text-slate-500">Create or select a test to record student marks.</p>}
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Student performance history</h2>
          <p className="text-sm text-slate-600">Average score and dated test results show each student's academic trend.</p>
        </div>
        <label className="block max-w-md text-sm font-medium text-slate-700">Student
          <select value={selectedStudentId} onChange={(event) => setSelectedStudentId(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2">
            <option value="">Select a student</option>
            {students.map((student) => <option key={student.id} value={student.id}>{student.student_name} · {student.grade}</option>)}
          </select>
        </label>
        {performance ? (
          <>
            <div className="rounded-xl bg-indigo-50 p-4"><p className="text-sm text-indigo-800">{performance.student_name} · Average</p><p className="text-2xl font-bold text-indigo-900">{performance.trend.length ? `${performance.average_percentage}%` : '—'}</p></div>
            <div className="overflow-x-auto rounded-xl border border-slate-200">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-3 py-3">Date</th><th className="px-3 py-3">Test</th><th className="px-3 py-3">Score</th><th className="px-3 py-3">Percentage</th></tr></thead>
                <tbody className="divide-y divide-slate-100">
                  {performance.trend.map((point) => <tr key={point.test_id}><td className="px-3 py-3">{point.test_date}</td><td className="px-3 py-3 font-medium">{point.test_title}</td><td className="px-3 py-3">{point.marks} / {point.max_marks}</td><td className="px-3 py-3">{point.percentage}%</td></tr>)}
                  {performance.trend.length === 0 ? <tr><td colSpan="4" className="px-3 py-6 text-center text-slate-500">No test results recorded for this student.</td></tr> : null}
                </tbody>
              </table>
            </div>
          </>
        ) : null}
      </section>
    </div>
  )
}
