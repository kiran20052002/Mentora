import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { StageBadge } from '../components/StageBadge'
import { useAuth } from '../context/AuthContext'
import { apiRequest, fetchAllPages } from '../lib/api'
import { LEAD_STAGES as PIPELINE_STAGES, canTransition, stageOptionsFor } from '../lib/leadStages'

export function PipelinePage() {
  const { token } = useAuth()
  const [leads, setLeads] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [draggedLeadId, setDraggedLeadId] = useState(null)
  const [movingLeadId, setMovingLeadId] = useState(null)

  const [pendingLostMove, setPendingLostMove] = useState(null)
  const [lostReason, setLostReason] = useState('')

  const fetchAllLeads = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      setLeads(await fetchAllPages('/leads', { token }))
    } catch (err) {
      setError(err.message || 'Failed to load pipeline.')
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => {
    fetchAllLeads()
  }, [fetchAllLeads])

  const executeTransition = async (leadId, targetStage, reason = null) => {
    setError('')
    setMovingLeadId(leadId)
    try {
      const updated = await apiRequest(`/leads/${leadId}/stage`, {
        method: 'PATCH',
        token,
        body: {
          stage: targetStage,
          ...(reason ? { lost_reason: reason } : {}),
        },
      })
      setLeads((prev) =>
        prev.map((item) => (item.id === leadId ? updated : item))
      )
      return true
    } catch (err) {
      setError(err.message || 'Invalid stage transition.')
      return false
    } finally {
      setMovingLeadId(null)
    }
  }

  const handleMoveRequest = (lead, targetStage) => {
    if (!lead || lead.stage === targetStage) return
    if (!canTransition(lead.stage, targetStage)) {
      setError(
        lead.stage === 'Enrolled'
          ? `${lead.student_name} is already enrolled and cannot be moved.`
          : `${lead.student_name} cannot move from ${lead.stage} to ${targetStage}.`
      )
      return
    }
    if (targetStage === 'Lost') {
      setPendingLostMove({ leadId: lead.id, studentName: lead.student_name })
      setLostReason('')
      return
    }
    executeTransition(lead.id, targetStage)
  }

  const handleConfirmLost = async (event) => {
    event.preventDefault()
    if (!pendingLostMove) return
    const moved = await executeTransition(pendingLostMove.leadId, 'Lost', lostReason.trim())
    if (moved) {
      setPendingLostMove(null)
      setLostReason('')
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Admission Pipeline</h1>
          <p className="text-sm text-slate-600">
            Drag and drop student leads across stages or use the stage selector.
          </p>
        </div>
        <Link
          to="/leads"
          className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
        >
          List view
        </Link>
      </div>

      {error ? (
        <div role="alert" className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      ) : null}

      {pendingLostMove ? (
        <form
          onSubmit={handleConfirmLost}
          className="rounded-2xl bg-rose-50 border border-rose-200 p-4 space-y-3"
        >
          <p className="text-sm font-semibold text-rose-900">
            Provide a lost reason for {pendingLostMove.studentName}
          </p>
          <div className="flex flex-wrap gap-2">
            <input
              type="text"
              required
              minLength={2}
              value={lostReason}
              onChange={(e) => setLostReason(e.target.value)}
              placeholder="e.g., Schedule conflict or joined elsewhere"
              className="flex-1 min-w-60 rounded-lg border border-rose-300 bg-white px-3 py-2 text-sm"
            />
            <button
              type="submit"
              className="rounded-lg bg-rose-600 px-3 py-2 text-sm font-semibold text-white hover:bg-rose-700 cursor-pointer"
            >
              Confirm Lost
            </button>
            <button
              type="button"
              onClick={() => setPendingLostMove(null)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 cursor-pointer"
            >
              Cancel
            </button>
          </div>
        </form>
      ) : null}

      {loading ? (
        <p className="text-sm text-slate-500">Loading pipeline...</p>
      ) : (
        <div className="grid gap-4 md:grid-cols-5">
          {PIPELINE_STAGES.map((stage) => {
            const stageLeads = leads.filter((l) => l.stage === stage)
            return (
              <section
                key={stage}
                aria-label={`${stage} column`}
                onDragOver={(e) => e.preventDefault()}
                onDrop={() => {
                  if (!draggedLeadId) return
                  const dragged = leads.find((l) => l.id === draggedLeadId)
                  setDraggedLeadId(null)
                  handleMoveRequest(dragged, stage)
                }}
                className="rounded-2xl bg-slate-100/80 border border-slate-200 p-3 flex flex-col gap-3 min-h-80"
              >
                <div className="flex items-center justify-between px-1">
                  <StageBadge stage={stage} />
                  <span className="text-xs font-semibold text-slate-500">
                    {stageLeads.length}
                  </span>
                </div>

                <div className="space-y-2.5">
                  {stageLeads.map((lead) => (
                    <article
                      key={lead.id}
                      draggable={lead.stage !== 'Enrolled' && movingLeadId !== lead.id}
                      onDragStart={() => setDraggedLeadId(lead.id)}
                      onDragEnd={() => setDraggedLeadId(null)}
                      className={`rounded-xl bg-white p-3 shadow-sm border border-slate-200 space-y-2 ${
                        lead.stage === 'Enrolled' ? '' : 'cursor-grab active:cursor-grabbing'
                      } ${movingLeadId === lead.id ? 'opacity-60' : ''}`}
                    >
                      <Link
                        to={`/leads/${lead.id}`}
                        className="block text-sm font-semibold text-indigo-600 hover:underline"
                      >
                        {lead.student_name}
                      </Link>
                      <p className="text-xs text-slate-600">
                        {lead.grade} · {lead.subject}
                      </p>
                      <p className="text-xs text-slate-500">
                        Parent: {lead.contact_name || '—'}
                      </p>
                      {lead.lost_reason ? (
                        <p className="text-xs text-rose-600">
                          Reason: {lead.lost_reason}
                        </p>
                      ) : null}
                      <select
                        aria-label={`Move ${lead.student_name} stage`}
                        value={lead.stage}
                        disabled={lead.stage === 'Enrolled' || movingLeadId === lead.id}
                        onChange={(e) => handleMoveRequest(lead, e.target.value)}
                        className="w-full rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-xs text-slate-700 disabled:opacity-60"
                      >
                        {stageOptionsFor(lead.stage).map((opt) => (
                          <option key={opt} value={opt}>
                            {opt}
                          </option>
                        ))}
                      </select>
                    </article>
                  ))}
                </div>
              </section>
            )
          })}
        </div>
      )}
    </div>
  )
}
