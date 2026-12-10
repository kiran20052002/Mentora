import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { apiRequest, fetchAllPages } from '../lib/api'
import { useDebouncedValue } from '../lib/useDebouncedValue'

// Enrolled and Lost leads cannot be booked for a trial.
const SCHEDULABLE_STAGES = ['Inquiry', 'Qualified', 'Trial']

const TRIAL_STATUSES = ['Scheduled', 'Completed', 'Cancelled', 'No-show']
const TRIAL_OUTCOMES = [
  { value: 'interested', label: 'Interested' },
  { value: 'follow_up', label: 'Follow-up' },
  { value: 'not_interested', label: 'Not Interested' },
  { value: 'enrolled', label: 'Enrolled' },
]

const STATUS_STYLES = {
  Scheduled: 'bg-sky-50 text-sky-700 border-sky-200',
  Completed: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Cancelled: 'bg-slate-100 text-slate-600 border-slate-200',
  'No-show': 'bg-rose-50 text-rose-700 border-rose-200',
}

export function TrialsPage() {
  const { token } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()
  const leadFilter = searchParams.get('lead_id') || ''
  const [trials, setTrials] = useState([])
  const [leads, setLeads] = useState([])
  const [viewMode, setViewMode] = useState('list')
  const [statusFilter, setStatusFilter] = useState('')
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // Schedule form state
  const [showScheduleForm, setShowScheduleForm] = useState(false)
  const [leadId, setLeadId] = useState(leadFilter)
  const [scheduledDate, setScheduledDate] = useState('')
  const [scheduledTime, setScheduledTime] = useState('17:00')
  const [subject, setSubject] = useState('')
  const [batch, setBatch] = useState('')
  const [assignedTutor, setAssignedTutor] = useState('')
  const [notes, setNotes] = useState('')
  const [submitting, setSubmitting] = useState(false)

  // Outcome modal/panel state
  const [outcomeTrial, setOutcomeTrial] = useState(null)
  const [outcomeStatus, setOutcomeStatus] = useState('Completed')
  const [attendance, setAttendance] = useState(true)
  const [outcome, setOutcome] = useState('interested')
  const [tutorFeedback, setTutorFeedback] = useState('')
  const [parentFeedback, setParentFeedback] = useState('')
  const [followUpDate, setFollowUpDate] = useState('')
  const [savingOutcome, setSavingOutcome] = useState(false)
  const debouncedSearch = useDebouncedValue(search.trim())

  const fetchTrials = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const params = new URLSearchParams()
      if (statusFilter) params.set('status', statusFilter)
      if (debouncedSearch) params.set('search', debouncedSearch)
      if (leadFilter) params.set('lead_id', leadFilter)
      const query = params.toString()
      const data = await apiRequest(`/trials${query ? `?${query}` : ''}`, { token })
      setTrials(data)
    } catch (err) {
      setError(err.message || 'Failed to load trials.')
    } finally {
      setLoading(false)
    }
  }, [token, statusFilter, debouncedSearch, leadFilter])

  const fetchLeads = useCallback(async () => {
    try {
      const items = (await fetchAllPages('/leads', { token })).filter((lead) =>
        SCHEDULABLE_STAGES.includes(lead.stage)
      )
      items.sort((a, b) => a.student_name.localeCompare(b.student_name))
      setLeads(items)
      setLeadId((prev) =>
        prev && items.some((lead) => lead.id === prev) ? prev : items[0]?.id || ''
      )
    } catch {
      // Non-fatal: the form explains that a lead is needed.
    }
  }, [token])

  // Pre-fill the subject from the selected lead (still editable).
  useEffect(() => {
    const lead = leads.find((item) => item.id === leadId)
    if (lead) setSubject(lead.subject)
  }, [leadId, leads])

  const openOutcome = (trial) => {
    setOutcomeTrial(trial)
    setOutcomeStatus(trial.status === 'No-show' ? 'No-show' : 'Completed')
    setAttendance(trial.attendance ?? trial.status !== 'No-show')
    setOutcome(trial.outcome || 'interested')
    setTutorFeedback(trial.tutor_feedback || '')
    setParentFeedback(trial.parent_feedback || '')
    setFollowUpDate(trial.follow_up_date || '')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  useEffect(() => {
    fetchTrials()
  }, [fetchTrials])

  useEffect(() => {
    fetchLeads()
  }, [fetchLeads])

  const handleSchedule = async (event) => {
    event.preventDefault()
    setSubmitting(true)
    setError('')
    try {
      await apiRequest('/trials', {
        method: 'POST',
        token,
        body: {
          lead_id: leadId,
          scheduled_date: scheduledDate,
          scheduled_time: scheduledTime,
          subject,
          batch,
          assigned_tutor: assignedTutor,
          notes: notes.trim() || null,
        },
      })
      setSubject('')
      setBatch('')
      setAssignedTutor('')
      setNotes('')
      setShowScheduleForm(false)
      await fetchTrials()
    } catch (err) {
      setError(err.message || 'Failed to schedule trial.')
    } finally {
      setSubmitting(false)
    }
  }

  const handleStatusChange = async (trialId, nextStatus) => {
    if (nextStatus === 'Cancelled' && !window.confirm('Cancel this trial class?')) return
    setError('')
    try {
      const updated = await apiRequest(`/trials/${trialId}`, {
        method: 'PATCH',
        token,
        body: { status: nextStatus },
      })
      setTrials((prev) => prev.map((t) => (t.id === trialId ? updated : t)))
    } catch (err) {
      setError(err.message || 'Failed to update trial status.')
    }
  }

  const handleRecordOutcome = async (event) => {
    event.preventDefault()
    if (!outcomeTrial) return
    setError('')
    setSavingOutcome(true)
    try {
      const updated = await apiRequest(`/trials/${outcomeTrial.id}/outcome`, {
        method: 'POST',
        token,
        body: {
          status: outcomeStatus,
          attendance,
          outcome,
          tutor_feedback: tutorFeedback.trim() || null,
          parent_feedback: parentFeedback.trim() || null,
          follow_up_date: followUpDate || null,
        },
      })
      setTrials((prev) =>
        prev.map((t) => (t.id === outcomeTrial.id ? updated : t))
      )
      setOutcomeTrial(null)
      setTutorFeedback('')
      setParentFeedback('')
      setFollowUpDate('')
    } catch (err) {
      setError(err.message || 'Failed to record trial outcome.')
    } finally {
      setSavingOutcome(false)
    }
  }

  const groupedByDate = trials.reduce((acc, item) => {
    const key = item.scheduled_date
    if (!acc[key]) acc[key] = []
    acc[key].push(item)
    return acc
  }, {})

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Trial Classes</h1>
          <p className="text-sm text-slate-600">
            Schedule trials, check tutor conflicts, and record outcomes.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-lg border border-slate-300 bg-white p-0.5">
            <button
              type="button"
              onClick={() => setViewMode('list')}
              className={`rounded-md px-3 py-1 text-xs font-semibold cursor-pointer ${
                viewMode === 'list'
                  ? 'bg-indigo-600 text-white'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              List View
            </button>
            <button
              type="button"
              onClick={() => setViewMode('calendar')}
              className={`rounded-md px-3 py-1 text-xs font-semibold cursor-pointer ${
                viewMode === 'calendar'
                  ? 'bg-indigo-600 text-white'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Calendar View
            </button>
          </div>
          <button
            type="button"
            onClick={() => setShowScheduleForm((v) => !v)}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 cursor-pointer"
          >
            {showScheduleForm ? 'Close form' : '+ Schedule trial'}
          </button>
        </div>
      </div>

      {error ? (
        <div role="alert" className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      ) : null}

      {showScheduleForm ? (
        <form
          onSubmit={handleSchedule}
          className="rounded-2xl bg-white p-6 shadow-sm border border-slate-200 space-y-4"
        >
          <h2 className="text-lg font-semibold text-slate-900">Schedule Trial Class</h2>
          {leads.length === 0 ? (
            <p className="text-sm text-amber-700">
              No leads can be scheduled. Trials can be booked for leads in the
              Inquiry, Qualified, or Trial stage.
            </p>
          ) : (
            <>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <div>
                  <label htmlFor="trial-lead" className="block text-sm font-medium text-slate-700">
                    Student lead
                  </label>
                  <select
                    id="trial-lead"
                    required
                    value={leadId}
                    onChange={(e) => setLeadId(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    {leads.map((l) => (
                      <option key={l.id} value={l.id}>
                        {l.student_name} ({l.subject})
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="trial-date" className="block text-sm font-medium text-slate-700">
                    Date
                  </label>
                  <input
                    id="trial-date"
                    type="date"
                    required
                    value={scheduledDate}
                    onChange={(e) => setScheduledDate(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div>
                  <label htmlFor="trial-time" className="block text-sm font-medium text-slate-700">
                    Time (HH:MM)
                  </label>
                  <input
                    id="trial-time"
                    type="time"
                    required
                    value={scheduledTime}
                    onChange={(e) => setScheduledTime(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div>
                  <label htmlFor="trial-subject" className="block text-sm font-medium text-slate-700">
                    Subject
                  </label>
                  <input
                    id="trial-subject"
                    type="text"
                    required
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                    placeholder="Mathematics"
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div>
                  <label htmlFor="trial-batch" className="block text-sm font-medium text-slate-700">
                    Batch
                  </label>
                  <input
                    id="trial-batch"
                    type="text"
                    required
                    value={batch}
                    onChange={(e) => setBatch(e.target.value)}
                    placeholder="Evening 5PM"
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div>
                  <label htmlFor="trial-tutor" className="block text-sm font-medium text-slate-700">
                    Assigned tutor
                  </label>
                  <input
                    id="trial-tutor"
                    type="text"
                    required
                    minLength={2}
                    value={assignedTutor}
                    onChange={(e) => setAssignedTutor(e.target.value)}
                    placeholder="Ms. Kapoor"
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="trial-notes" className="block text-sm font-medium text-slate-700">
                  Notes (optional)
                </label>
                <input
                  id="trial-notes"
                  type="text"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
              >
                {submitting ? 'Scheduling...' : 'Confirm schedule'}
              </button>
            </>
          )}
        </form>
      ) : null}

      {outcomeTrial ? (
        <form
          onSubmit={handleRecordOutcome}
          className="rounded-2xl bg-indigo-50/60 border border-indigo-200 p-6 space-y-4"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-slate-900">
              Record Trial Outcome — {outcomeTrial.student_name}
            </h2>
            <button
              type="button"
              onClick={() => setOutcomeTrial(null)}
              className="text-sm text-slate-600 hover:text-slate-900 cursor-pointer"
            >
              Close
            </button>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label htmlFor="outcome-status" className="block text-xs font-medium text-slate-700">
                Trial status
              </label>
              <select
                id="outcome-status"
                value={outcomeStatus}
                onChange={(e) => {
                  setOutcomeStatus(e.target.value)
                  if (e.target.value === 'No-show') setAttendance(false)
                }}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="Completed">Completed</option>
                <option value="No-show">No-show</option>
              </select>
            </div>

            <div>
              <label htmlFor="outcome-result" className="block text-xs font-medium text-slate-700">
                Outcome
              </label>
              <select
                id="outcome-result"
                value={outcome}
                onChange={(e) => setOutcome(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {TRIAL_OUTCOMES.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="follow-up-date" className="block text-xs font-medium text-slate-700">
                Follow-up date
              </label>
              <input
                id="follow-up-date"
                type="date"
                value={followUpDate}
                onChange={(e) => setFollowUpDate(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>
          </div>

          <label className="inline-flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={attendance && outcomeStatus !== 'No-show'}
              disabled={outcomeStatus === 'No-show'}
              onChange={(e) => setAttendance(e.target.checked)}
            />
            Student attended the trial class
          </label>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="tutor-feedback" className="block text-xs font-medium text-slate-700">
                Tutor feedback
              </label>
              <textarea
                id="tutor-feedback"
                rows={2}
                value={tutorFeedback}
                onChange={(e) => setTutorFeedback(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="parent-feedback" className="block text-xs font-medium text-slate-700">
                Parent feedback
              </label>
              <textarea
                id="parent-feedback"
                rows={2}
                value={parentFeedback}
                onChange={(e) => setParentFeedback(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={savingOutcome}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
          >
            {savingOutcome ? 'Saving...' : 'Save outcome'}
          </button>
        </form>
      ) : null}

      {leadFilter ? (
        <div className="flex flex-wrap items-center gap-3 rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2 text-sm text-indigo-800">
          Showing trials for one lead.
          <button
            type="button"
            onClick={() => setSearchParams({}, { replace: true })}
            className="font-semibold underline cursor-pointer"
          >
            Show all trials
          </button>
        </div>
      ) : null}

      <div className="flex flex-wrap gap-3">
        <input
          type="search"
          aria-label="Search trials"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search student, subject, batch, or tutor..."
          className="flex-1 min-w-60 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        />
        <select
          aria-label="Filter trials by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All statuses</option>
          {TRIAL_STATUSES.map((st) => (
            <option key={st} value={st}>
              {st}
            </option>
          ))}
        </select>
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Loading trials...</p>
      ) : trials.length === 0 ? (
        <div className="rounded-2xl bg-white p-6 border border-slate-200 text-sm text-slate-500">
          No trial classes scheduled yet.
        </div>
      ) : viewMode === 'calendar' ? (
        <div className="space-y-4">
          {Object.entries(groupedByDate).map(([dateKey, items]) => (
            <section
              key={dateKey}
              className="rounded-2xl bg-white p-5 shadow-sm border border-slate-200 space-y-3"
            >
              <h2 className="text-sm font-bold text-slate-900">{dateKey}</h2>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {items.map((trial) => (
                  <div
                    key={trial.id}
                    className="rounded-xl border border-slate-200 p-3 space-y-1.5"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-indigo-600">
                        {trial.scheduled_time}
                      </span>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-xs font-semibold ${
                          STATUS_STYLES[trial.status] || ''
                        }`}
                      >
                        {trial.status}
                      </span>
                    </div>
                    <Link
                      to={`/leads/${trial.lead_id}`}
                      className="block text-sm font-semibold text-slate-900 hover:underline"
                    >
                      {trial.student_name}
                    </Link>
                    <p className="text-xs text-slate-600">
                      {trial.subject} · {trial.batch} · {trial.assigned_tutor}
                    </p>
                  </div>
                ))}
              </div>
            </section>
          ))}
        </div>
      ) : (
        <div className="overflow-x-auto rounded-2xl bg-white shadow-sm border border-slate-200">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Date & Time</th>
                <th className="px-4 py-3">Student</th>
                <th className="px-4 py-3">Subject & Batch</th>
                <th className="px-4 py-3">Tutor</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Outcome</th>
                <th className="px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {trials.map((trial) => (
                <tr key={trial.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium text-slate-900">
                    {trial.scheduled_date} {trial.scheduled_time}
                  </td>
                  <td className="px-4 py-3">
                    <Link
                      to={`/leads/${trial.lead_id}`}
                      className="font-medium text-indigo-600 hover:underline"
                    >
                      {trial.student_name}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    {trial.subject} · {trial.batch}
                  </td>
                  <td className="px-4 py-3 text-slate-700">{trial.assigned_tutor}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-flex rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                        STATUS_STYLES[trial.status] || ''
                      }`}
                    >
                      {trial.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-600 capitalize">
                    {trial.outcome ? trial.outcome.replace('_', ' ') : '—'}
                  </td>
                  <td className="px-4 py-3 flex flex-wrap gap-2">
                    {trial.status === 'Cancelled' ? null : (
                      <button
                        type="button"
                        onClick={() => openOutcome(trial)}
                        className="text-xs font-semibold text-indigo-600 hover:underline cursor-pointer"
                      >
                        {trial.outcome ? 'Edit outcome' : 'Record outcome'}
                      </button>
                    )}
                    {trial.status === 'Scheduled' ? (
                      <button
                        type="button"
                        onClick={() => handleStatusChange(trial.id, 'Cancelled')}
                        className="text-xs font-medium text-slate-600 hover:underline cursor-pointer"
                      >
                        Cancel
                      </button>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
