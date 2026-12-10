import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { FollowUpEmailPanel } from '../components/FollowUpEmailPanel'
import { AIFormattedText } from '../components/AIFormattedText'
import { ActivityTimeline } from '../components/ActivityTimeline'
import { StageBadge } from '../components/StageBadge'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'
import { stageOptionsFor } from '../lib/leadStages'

const SOURCES = [
  { value: 'website', label: 'Website' },
  { value: 'referral', label: 'Referral' },
  { value: 'walk_in', label: 'Walk-in' },
  { value: 'social_media', label: 'Social Media' },
  { value: 'phone', label: 'Phone' },
  { value: 'other', label: 'Other' },
]
const CONVERTIBLE_STAGES = ['Qualified', 'Trial', 'Enrolled']

export function LeadDetailPage() {
  const { leadId } = useParams()
  const { token } = useAuth()
  const navigate = useNavigate()
  const [editing, setEditing] = useState(false)
  const [editForm, setEditForm] = useState(null)
  const [savingEdit, setSavingEdit] = useState(false)
  const [deleting, setDeleting] = useState(false)

  const [lead, setLead] = useState(null)
  const [activities, setActivities] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [targetStage, setTargetStage] = useState('Inquiry')
  const [lostReason, setLostReason] = useState('')
  const [transitioning, setTransitioning] = useState(false)
  const [converting, setConverting] = useState(false)
  const [convertedStudent, setConvertedStudent] = useState(null)
  const [leadScore, setLeadScore] = useState(null)
  const [scoreOverride, setScoreOverride] = useState('')
  const [scoreReason, setScoreReason] = useState('')
  const [scoreBusy, setScoreBusy] = useState(false)
  const [emailDraft, setEmailDraft] = useState(null)

  const loadData = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [leadData, activityData, scoreData, draftData] = await Promise.all([
        apiRequest(`/leads/${leadId}`, { token }),
        apiRequest(`/leads/${leadId}/activities`, { token }),
        apiRequest(`/ai/leads/${leadId}/score`, { token }).catch((err) => {
          if (err.status === 404) return null
          throw err
        }),
        apiRequest(`/ai/drafts?lead_id=${encodeURIComponent(leadId)}`, { token }),
      ])
      setLead(leadData)
      setTargetStage(leadData.stage)
      setLostReason(leadData.lost_reason || '')
      setActivities(activityData)
      setLeadScore(scoreData)
      setEmailDraft(draftData[0] || null)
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

  const startEditing = () => {
    setEditForm({
      student_name: lead.student_name,
      grade: lead.grade,
      subject: lead.subject,
      source: lead.source,
      preferred_batch: lead.preferred_batch || '',
      notes: lead.notes || '',
    })
    setError('')
    setEditing(true)
  }

  const setEditField = (event) =>
    setEditForm((current) => ({ ...current, [event.target.name]: event.target.value }))

  const handleSaveEdit = async (event) => {
    event.preventDefault()
    setSavingEdit(true)
    setError('')
    try {
      const updated = await apiRequest(`/leads/${lead.id}`, {
        method: 'PATCH',
        token,
        body: {
          student_name: editForm.student_name.trim(),
          grade: editForm.grade.trim(),
          subject: editForm.subject.trim(),
          source: editForm.source,
          preferred_batch: editForm.preferred_batch.trim() || null,
          notes: editForm.notes.trim() || null,
        },
      })
      setLead(updated)
      setEditing(false)
    } catch (err) {
      setError(err.message || 'Failed to save lead.')
    } finally {
      setSavingEdit(false)
    }
  }

  const handleDelete = async () => {
    if (
      !window.confirm(
        `Delete the inquiry for ${lead.student_name}? Its activity history will be removed. This cannot be undone.`
      )
    ) {
      return
    }
    setDeleting(true)
    setError('')
    try {
      await apiRequest(`/leads/${lead.id}`, { method: 'DELETE', token })
      navigate('/leads', { replace: true })
    } catch (err) {
      setError(err.message || 'Failed to delete lead.')
      setDeleting(false)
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

  const handleScore = async () => {
    setError('')
    setScoreBusy(true)
    try {
      setLeadScore(await apiRequest(`/ai/leads/${leadId}/score`, {
        method: 'POST',
        token,
      }))
    } catch (err) {
      setError(err.message || 'Failed to calculate lead score.')
    } finally {
      setScoreBusy(false)
    }
  }

  const handleScoreExplanation = async () => {
    setError('')
    setScoreBusy(true)
    try {
      setLeadScore(await apiRequest(`/ai/leads/${leadId}/score/explanation`, {
        method: 'POST',
        token,
      }))
    } catch (err) {
      setError(err.message || 'Failed to explain lead score.')
    } finally {
      setScoreBusy(false)
    }
  }

  const handleScoreOverride = async (event) => {
    event.preventDefault()
    if (!leadScore) return
    setScoreBusy(true)
    setError('')
    try {
      setLeadScore(await apiRequest(`/ai/leads/${leadId}/score/override`, {
        method: 'POST',
        token,
        body: { score: Number(scoreOverride), reason: scoreReason },
      }))
    } catch (err) {
      setError(err.message || 'Failed to override lead score.')
    } finally {
      setScoreBusy(false)
    }
  }

  const handleScoreDismiss = async () => {
    if (!leadScore) return
    setScoreBusy(true)
    setError('')
    try {
      setLeadScore(await apiRequest(`/ai/leads/${leadId}/score/dismiss`, {
        method: 'POST',
        token,
        body: { reason: scoreReason },
      }))
    } catch (err) {
      setError(err.message || 'Failed to dismiss lead score.')
    } finally {
      setScoreBusy(false)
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
        <div className="flex flex-wrap gap-2">
          <Link
            to={`/trials?lead_id=${lead.id}`}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Trials
          </Link>
          <button
            type="button"
            onClick={editing ? () => setEditing(false) : startEditing}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
          >
            {editing ? 'Cancel edit' : 'Edit lead'}
          </button>
          {lead.student_id ? null : (
            <button
              type="button"
              onClick={handleDelete}
              disabled={deleting}
              className="rounded-lg border border-red-200 bg-white px-3 py-1.5 text-sm font-medium text-red-700 hover:bg-red-50 disabled:opacity-60 cursor-pointer"
            >
              {deleting ? 'Deleting...' : 'Delete'}
            </button>
          )}
        </div>
      </div>

      {editing && editForm ? (
        <form
          onSubmit={handleSaveEdit}
          className="rounded-2xl bg-white p-6 shadow-sm border border-slate-200 space-y-4"
        >
          <h2 className="text-lg font-semibold text-slate-900">Edit lead</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[
              ['student_name', 'Student name', true],
              ['grade', 'Grade', true],
              ['subject', 'Subject', true],
              ['preferred_batch', 'Preferred batch (optional)', false],
            ].map(([name, label, required]) => (
              <label key={name} className="block text-sm font-medium text-slate-700">
                {label}
                <input
                  name={name}
                  required={required}
                  minLength={name === 'student_name' ? 2 : undefined}
                  value={editForm[name]}
                  onChange={setEditField}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </label>
            ))}
            <label className="block text-sm font-medium text-slate-700">
              Inquiry source
              <select
                name="source"
                value={editForm.source}
                onChange={setEditField}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {SOURCES.map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <label className="block text-sm font-medium text-slate-700">
            Notes
            <textarea
              name="notes"
              rows={2}
              value={editForm.notes}
              onChange={setEditField}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
          <button
            type="submit"
            disabled={savingEdit}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
          >
            {savingEdit ? 'Saving...' : 'Save changes'}
          </button>
        </form>
      ) : null}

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
                {stageOptionsFor(lead.stage).map((st) => (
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
              Lead scoring
            </h2>
            <p className="text-xs text-slate-500">
              Transparent rule-based recommendation; not a validated prediction.
            </p>
            {leadScore ? (
              <>
                <p className="text-lg font-bold text-indigo-700">
                  {leadScore.score}/100
                  {leadScore.rule_score !== leadScore.score ? (
                    <span className="ml-2 text-xs font-medium text-slate-500">
                      rule score {leadScore.rule_score}
                    </span>
                  ) : null}
                </p>
                <p className="text-xs text-slate-600">Status: {leadScore.state}</p>
                {leadScore.explanation ? (
                  <AIFormattedText
                    text={leadScore.explanation}
                    className="text-sm"
                  />
                ) : null}
                <details className="text-xs text-slate-600">
                  <summary className="cursor-pointer font-medium">Scoring factors</summary>
                  <dl className="mt-2 space-y-1">
                    {Object.entries(leadScore.factors).map(([name, value]) => (
                      <div key={name} className="flex justify-between gap-2">
                        <dt>{name.replaceAll('_', ' ')}</dt>
                        <dd className="text-right">{JSON.stringify(value)}</dd>
                      </div>
                    ))}
                  </dl>
                </details>
                {leadScore.state === 'active' ? (
                  <>
                    <button
                      type="button"
                      onClick={handleScoreExplanation}
                      disabled={scoreBusy}
                      className="w-full rounded-lg border border-indigo-200 px-3 py-2 text-xs font-semibold text-indigo-700 disabled:opacity-60"
                    >
                      Explain score with AI
                    </button>
                    <form onSubmit={handleScoreOverride} className="space-y-2">
                      <label className="block text-xs font-medium text-slate-700">
                        Tutor override (0–100)
                        <input
                          type="number"
                          min="0"
                          max="100"
                          required
                          value={scoreOverride}
                          onChange={(event) => setScoreOverride(event.target.value)}
                          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                        />
                      </label>
                      <input
                        value={scoreReason}
                        onChange={(event) => setScoreReason(event.target.value)}
                        required
                        maxLength={500}
                        placeholder="Reason for override or dismissal"
                        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                      />
                      <button
                        type="submit"
                        disabled={scoreBusy || scoreOverride === ''}
                        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 disabled:opacity-60"
                      >
                        Save tutor override
                      </button>
                      <button
                        type="button"
                        onClick={handleScoreDismiss}
                        disabled={scoreBusy || scoreReason.trim().length < 2}
                        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 disabled:opacity-60"
                      >
                        Dismiss recommendation
                      </button>
                    </form>
                  </>
                ) : (
                  <p className="text-xs text-slate-500">
                    {leadScore.override_reason || 'Recommendation dismissed by tutor.'}
                  </p>
                )}
              </>
            ) : (
              <button
                type="button"
                onClick={handleScore}
                disabled={scoreBusy}
                className="w-full rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white disabled:opacity-60"
              >
                Calculate rule-based score
              </button>
            )}
          </div>

          <div className="rounded-2xl bg-white p-6 shadow-sm border border-slate-200 space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
              Enrollment
            </h2>
            {convertedStudent || lead.student_id ? (
              <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-800 space-y-1">
                <p className="font-semibold">
                  Enrolled as a student
                  {convertedStudent ? ` (${convertedStudent.student_name})` : ''}
                </p>
                <div className="flex gap-3">
                  <Link to="/students" className="font-semibold underline">
                    View in Students
                  </Link>
                  <Link
                    to={`/students/${convertedStudent?.id || lead.student_id}/fees`}
                    className="font-semibold underline"
                  >
                    Fees
                  </Link>
                </div>
              </div>
            ) : !CONVERTIBLE_STAGES.includes(lead.stage) ? (
              <p className="text-xs text-slate-500">
                Move this lead to Qualified or Trial before enrolling the student.
              </p>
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
          <div className="mt-6">
            <FollowUpEmailPanel
              leadId={lead.id}
              token={token}
              draft={emailDraft}
              onDraftChange={setEmailDraft}
            />
          </div>
        </div>
      </div>
    </div>
  )
}
