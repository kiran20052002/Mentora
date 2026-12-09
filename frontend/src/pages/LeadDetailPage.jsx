import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ActivityTimeline } from '../components/ActivityTimeline'
import { StageBadge } from '../components/StageBadge'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'

const STAGES = ['Inquiry', 'Qualified', 'Trial', 'Enrolled', 'Lost']

export function LeadDetailPage() {
  const { leadId } = useParams()
  const { token } = useAuth()

  const [lead, setLead] = useState(null)
  const [activities, setActivities] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [targetStage, setTargetStage] = useState('Inquiry')
  const [lostReason, setLostReason] = useState('')
  const [transitioning, setTransitioning] = useState(false)
  const [converting, setConverting] = useState(false)
  const [convertedStudent, setConvertedStudent] = useState(null)

  const loadData = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [leadData, activityData] = await Promise.all([
        apiRequest(`/leads/${leadId}`, { token }),
        apiRequest(`/leads/${leadId}/activities`, { token }),
      ])
      setLead(leadData)
      setTargetStage(leadData.stage)
      setLostReason(leadData.lost_reason || '')
      setActivities(activityData)
    } catch (err) {
      setError(err.message || 'Failed to load lead details.')
    } finally {
      setLoading(false)
    }
  }, [leadId, token])

  useEffect(() => {
    loadData()
  }, [loadData])

  const handleStageUpdate = async (event) => {
    event.preventDefault()
    if (!lead || targetStage === lead.stage) return
    setError('')
    setTransitioning(true)
    try {
      const updated = await apiRequest(`/leads/${lead.id}/stage`, {
        method: 'PATCH',
        token,
        body: {
          stage: targetStage,
          ...(targetStage === 'Lost' ? { lost_reason: lostReason.trim() } : {}),
        },
      })
      setLead(updated)
      const latestActivities = await apiRequest(`/leads/${leadId}/activities`, {
        token,
      })
      setActivities(latestActivities)
    } catch (err) {
      setError(err.message || 'Failed to transition stage.')
    } finally {
      setTransitioning(false)
    }
  }

  const handleAddActivity = async (payload) => {
    const created = await apiRequest(`/leads/${leadId}/activities`, {
      method: 'POST',
      token,
      body: payload,
    })
    setActivities((prev) => [created, ...prev])
  }

  const handleConvertToStudent = async () => {
    if (!lead) return
    setError('')
    setConverting(true)
    try {
      const student = await apiRequest(`/leads/${lead.id}/convert`, {
        method: 'POST',
        token,
        body: { batch: lead.preferred_batch || null },
      })
      setConvertedStudent(student)
      await loadData()
    } catch (err) {
      setError(err.message || 'Failed to convert lead to student.')
    } finally {
      setConverting(false)
    }
  }

  if (loading) {
    return <p className="text-sm text-slate-500">Loading lead...</p>
  }

  if (!lead) {
    return (
      <div className="space-y-4">
        <div role="alert" className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
          {error || 'Lead not found.'}
        </div>
        <Link to="/leads" className="text-sm font-semibold text-indigo-600">
          ← Back to leads
        </Link>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link to="/leads" className="text-xs font-semibold text-indigo-600 hover:underline">
            ← All Leads
          </Link>
          <div className="mt-1 flex items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-900">{lead.student_name}</h1>
            <StageBadge stage={lead.stage} />
          </div>
          <p className="text-sm text-slate-600">
            {lead.grade} · {lead.subject} · Source: {lead.source.replace('_', ' ')}
          </p>
        </div>
      </div>

      {error ? (
        <div role="alert" className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6">
          <div className="rounded-2xl bg-white p-6 shadow-sm border border-slate-200 space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
              Lead Information
            </h2>
            <div>
              <p className="text-xs text-slate-500">Parent Contact</p>
              <Link
                to={`/contacts/${lead.contact_id}`}
                className="text-sm font-semibold text-indigo-600 hover:underline"
              >
                {lead.contact_name || 'View Contact'}
              </Link>
              {lead.contact_phone ? (
                <p className="text-xs text-slate-500">{lead.contact_phone}</p>
              ) : null}
            </div>
            <div>
              <p className="text-xs text-slate-500">Preferred Batch</p>
              <p className="text-sm text-slate-900">{lead.preferred_batch || '—'}</p>
            </div>
            {lead.lost_reason ? (
              <div>
                <p className="text-xs text-rose-500">Lost Reason</p>
                <p className="text-sm text-rose-700">{lead.lost_reason}</p>
              </div>
            ) : null}
            <div>
              <p className="text-xs text-slate-500">Notes</p>
              <p className="text-sm text-slate-700">{lead.notes || '—'}</p>
            </div>
          </div>

          <form
            onSubmit={handleStageUpdate}
            className="rounded-2xl bg-white p-6 shadow-sm border border-slate-200 space-y-4"
          >
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
              Pipeline Stage
            </h2>
            <div>
              <label htmlFor="stage-select" className="block text-xs font-medium text-slate-700">
                Move to stage
              </label>
              <select
                id="stage-select"
                value={targetStage}
                onChange={(e) => setTargetStage(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {STAGES.map((st) => (
                  <option key={st} value={st}>
                    {st}
                  </option>
                ))}
              </select>
            </div>

            {targetStage === 'Lost' ? (
              <div>
                <label htmlFor="lost-reason" className="block text-xs font-medium text-slate-700">
                  Lost reason
                </label>
                <input
                  id="lost-reason"
                  type="text"
                  required
                  value={lostReason}
                  onChange={(e) => setLostReason(e.target.value)}
                  placeholder="Why was this lead lost?"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            ) : null}

            <button
              type="submit"
              disabled={transitioning || targetStage === lead.stage}
              className="w-full rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
            >
              {transitioning ? 'Updating...' : 'Update stage'}
            </button>
          </form>

          <div className="rounded-2xl bg-white p-6 shadow-sm border border-slate-200 space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
              Enrollment
            </h2>
            {convertedStudent ? (
              <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-800 space-y-1">
                <p className="font-semibold">
                  Enrolled as Active student ({convertedStudent.student_name})
                </p>
                <Link to="/students" className="font-semibold underline">
                  View in Students
                </Link>
              </div>
            ) : (
              <button
                type="button"
                disabled={converting}
                onClick={handleConvertToStudent}
                className="w-full rounded-lg bg-emerald-600 px-3 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-60 cursor-pointer"
              >
                {converting ? 'Converting...' : 'Convert to Active Student'}
              </button>
            )}
          </div>
        </div>

        <div className="lg:col-span-2">
          <ActivityTimeline
            activities={activities}
            onAddActivity={handleAddActivity}
            loading={false}
          />
        </div>
      </div>
    </div>
  )
}
