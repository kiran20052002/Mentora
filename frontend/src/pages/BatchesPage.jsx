import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'

const EMPTY_FORM = {
  name: '',
  subject: '',
  grade: '',
  schedule: '',
  capacity: '10',
  assigned_tutor: '',
}

export function BatchesPage() {
  const { token } = useAuth()
  const [batches, setBatches] = useState([])
  const [students, setStudents] = useState([])
  const [form, setForm] = useState(EMPTY_FORM)
  const [editingId, setEditingId] = useState('')
  const [selectedStudents, setSelectedStudents] = useState({})
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const loadData = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [batchData, studentData] = await Promise.all([
        apiRequest('/batches', { token }),
        apiRequest('/students', { token }),
      ])
      setBatches(batchData)
      setStudents(studentData)
    } catch (err) {
      setError(err.message || 'Failed to load batches.')
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => {
    loadData()
  }, [loadData])

  const setField = (event) => {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  const resetForm = () => {
    setForm(EMPTY_FORM)
    setEditingId('')
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setSubmitting(true)
    setError('')
    try {
      const body = { ...form, capacity: Number(form.capacity) }
      await apiRequest(editingId ? `/batches/${editingId}` : '/batches', {
        method: editingId ? 'PATCH' : 'POST',
        token,
        body,
      })
      resetForm()
      await loadData()
    } catch (err) {
      setError(err.message || 'Failed to save batch.')
    } finally {
      setSubmitting(false)
    }
  }

  const handleEdit = (batch) => {
    setEditingId(batch.id)
    setForm({
      name: batch.name,
      subject: batch.subject,
      grade: batch.grade,
      schedule: batch.schedule,
      capacity: String(batch.capacity),
      assigned_tutor: batch.assigned_tutor,
    })
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const handleDelete = async (batch) => {
    if (!window.confirm(`Delete the batch "${batch.name}"? This cannot be undone.`)) return
    const batchId = batch.id
    setError('')
    try {
      await apiRequest(`/batches/${batchId}`, { method: 'DELETE', token })
      await loadData()
    } catch (err) {
      setError(err.message || 'Failed to delete batch.')
    }
  }

  const handleAssignment = async (batchId) => {
    const studentId = selectedStudents[batchId]
    if (!studentId) return
    setError('')
    try {
      await apiRequest(`/batches/${batchId}/students`, {
        method: 'POST',
        token,
        body: { student_id: studentId },
      })
      setSelectedStudents((current) => ({ ...current, [batchId]: '' }))
      await loadData()
    } catch (err) {
      setError(err.message || 'Failed to assign student.')
    }
  }

  const removeStudent = async (batchId, student) => {
    if (!window.confirm(`Remove ${student.student_name} from this batch?`)) return
    const studentId = student.id
    setError('')
    try {
      await apiRequest(`/batches/${batchId}/students/${studentId}`, {
        method: 'DELETE',
        token,
      })
      await loadData()
    } catch (err) {
      setError(err.message || 'Failed to remove student.')
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Batches</h1>
        <p className="text-sm text-slate-600">Organize students by subject, grade, schedule, and tutor.</p>
      </div>

      {error ? <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div> : null}

      <form onSubmit={handleSubmit} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <h2 className="text-lg font-semibold text-slate-900">{editingId ? 'Edit batch' : 'Create a batch'}</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[
            ['name', 'Batch name', 'Evening Algebra'],
            ['subject', 'Subject', 'Mathematics'],
            ['grade', 'Grade', 'Grade 10'],
            ['schedule', 'Schedule', 'Mon/Wed 5:00 PM'],
            ['capacity', 'Capacity', '10'],
            ['assigned_tutor', 'Assigned tutor', 'Tutor name'],
          ].map(([name, label, placeholder]) => (
            <label key={name} className="text-sm font-medium text-slate-700">
              {label}
              <input
                name={name}
                type={name === 'capacity' ? 'number' : 'text'}
                min={name === 'capacity' ? '1' : undefined}
                max={name === 'capacity' ? '500' : undefined}
                required
                value={form[name]}
                onChange={setField}
                placeholder={placeholder}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </label>
          ))}
        </div>
        <div className="flex flex-wrap gap-2">
          <button disabled={submitting} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60">
            {submitting ? 'Saving...' : editingId ? 'Save changes' : 'Create batch'}
          </button>
          {editingId ? <button type="button" onClick={resetForm} className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700">Cancel</button> : null}
        </div>
      </form>

      {loading ? <p className="text-sm text-slate-500">Loading batches...</p> : batches.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-500">No batches created yet.</div>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {batches.map((batch) => {
            const members = students.filter((student) => batch.student_ids.includes(student.id))
            const assignable = students.filter((student) => !batch.student_ids.includes(student.id))
            return (
              <section key={batch.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-semibold text-slate-900">{batch.name}</h2>
                    <p className="text-sm text-slate-600">{batch.subject} · {batch.grade}</p>
                    <p className="mt-1 text-sm text-slate-600">{batch.schedule} · {batch.assigned_tutor}</p>
                  </div>
                  <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
                    {batch.enrolled_student_count}/{batch.capacity} students
                  </span>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button type="button" onClick={() => handleEdit(batch)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50">Edit</button>
                  <button type="button" onClick={() => handleDelete(batch)} className="rounded-lg border border-red-200 px-3 py-1.5 text-sm font-medium text-red-700 hover:bg-red-50">Delete</button>
                  <Link to={`/attendance?batch_id=${batch.id}`} className="rounded-lg border border-indigo-200 px-3 py-1.5 text-sm font-medium text-indigo-700 hover:bg-indigo-50">Attendance</Link>
                </div>
                <div className="flex flex-col gap-2 sm:flex-row">
                  <select
                    aria-label={`Student to assign to ${batch.name}`}
                    value={selectedStudents[batch.id] || ''}
                    onChange={(event) => setSelectedStudents((current) => ({ ...current, [batch.id]: event.target.value }))}
                    className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="">Select a student to assign</option>
                    {assignable.map((student) => <option key={student.id} value={student.id}>{student.student_name}</option>)}
                  </select>
                  <button type="button" onClick={() => handleAssignment(batch.id)} disabled={!selectedStudents[batch.id] || batch.enrolled_student_count >= batch.capacity} className="rounded-lg bg-slate-900 px-3 py-2 text-sm font-medium text-white disabled:opacity-50">Assign</button>
                </div>
                {batch.enrolled_student_count >= batch.capacity ? (
                  <p className="text-xs font-medium text-amber-700">
                    This batch is full. Increase its capacity to assign more students.
                  </p>
                ) : null}
                <ul className="divide-y divide-slate-100">
                  {members.map((student) => (
                    <li key={student.id} className="flex items-center justify-between gap-3 py-2 text-sm">
                      <span className="text-slate-700">{student.student_name}</span>
                      <button type="button" onClick={() => removeStudent(batch.id, student)} className="text-xs font-medium text-red-700 hover:underline">Remove</button>
                    </li>
                  ))}
                  {members.length === 0 ? <li className="py-2 text-sm text-slate-500">No students assigned.</li> : null}
                </ul>
              </section>
            )
          })}
        </div>
      )}
    </div>
  )
}
