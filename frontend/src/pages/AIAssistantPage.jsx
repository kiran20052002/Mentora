import { useEffect, useState } from 'react'
import { AIEmailDraft } from '../components/AIEmailDraft'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'

export function AIAssistantPage() {
  const { token } = useAuth()
  const [students, setStudents] = useState([])
  const [selectedStudentId, setSelectedStudentId] = useState('')
  const [fees, setFees] = useState([])
  const [emailDrafts, setEmailDrafts] = useState([])
  const [usage, setUsage] = useState(null)
  const [insights, setInsights] = useState([])
  const [query, setQuery] = useState('')
  const [copilotResult, setCopilotResult] = useState(null)
  const [feeQuestion, setFeeQuestion] = useState('')
  const [feeAnswer, setFeeAnswer] = useState(null)
  const [draft, setDraft] = useState(null)
  const [feedback, setFeedback] = useState({})
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let active = true
    Promise.all([
      apiRequest('/students', { token }),
      apiRequest('/ai/usage', { token }),
      apiRequest('/ai/retention/insights', { token }),
    ])
      .then(([studentData, usageData, insightData]) => {
        if (!active) return
        setStudents(studentData)
        setSelectedStudentId(studentData[0]?.id || '')
        setUsage(usageData)
        setInsights(insightData)
      })
      .catch((requestError) => {
        if (active) setError(requestError.message || 'Failed to load AI workspace.')
      })
    return () => {
      active = false
    }
  }, [token])

  useEffect(() => {
    let active = true
    const fetchStudentRecords = async () => {
      if (!selectedStudentId) {
        setFees([])
        setEmailDrafts([])
        return
      }
      try {
        const [records, draftRecords] = await Promise.all([
          apiRequest(`/fees?student_id=${encodeURIComponent(selectedStudentId)}`, { token }),
          apiRequest(`/ai/drafts?student_id=${encodeURIComponent(selectedStudentId)}`, { token }),
        ])
        if (!active) return
        setFees(records)
        setEmailDrafts(draftRecords)
      } catch (requestError) {
        if (active) setError(requestError.message || 'Failed to load student fees.')
      }
    }
    fetchStudentRecords()
    return () => {
      active = false
    }
  }, [selectedStudentId, token])

  const runCopilot = async (event) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    setCopilotResult(null)
    try {
      const result = await apiRequest('/ai/copilot', {
        method: 'POST',
        token,
        body: { query },
      })
      setCopilotResult(result)
      setUsage(await apiRequest('/ai/usage', { token }))
    } catch (requestError) {
      setError(requestError.message || 'Copilot could not answer this question.')
    } finally {
      setBusy(false)
    }
  }

  const askFeeQuestion = async (event) => {
    event.preventDefault()
    if (!selectedStudentId) return
    setBusy(true)
    setError('')
    setFeeAnswer(null)
    try {
      const result = await apiRequest(
        `/ai/students/${encodeURIComponent(selectedStudentId)}/fees/answer`,
        { method: 'POST', token, body: { question: feeQuestion } }
      )
      setFeeAnswer(result)
      setUsage(await apiRequest('/ai/usage', { token }))
    } catch (requestError) {
      setError(requestError.message || 'Fee assistant could not answer.')
    } finally {
      setBusy(false)
    }
  }

  const createReminder = async (feeId) => {
    setBusy(true)
    setError('')
    try {
      const result = await apiRequest(
        `/ai/students/${encodeURIComponent(selectedStudentId)}/fees/${encodeURIComponent(feeId)}/reminder-draft`,
        { method: 'POST', token }
      )
      setDraft(result)
      setEmailDrafts((current) => [result, ...current])
      setUsage(await apiRequest('/ai/usage', { token }))
    } catch (requestError) {
      setError(requestError.message || 'Could not create a fee reminder draft.')
    } finally {
      setBusy(false)
    }
  }

  const generateInsights = async () => {
    setBusy(true)
    setError('')
    try {
      const records = await apiRequest('/ai/retention/insights/generate', {
        method: 'POST',
        token,
      })
      setInsights(records)
    } catch (requestError) {
      setError(requestError.message || 'Could not generate retention insights.')
    } finally {
      setBusy(false)
    }
  }

  const submitFeedback = async (insightId) => {
    setError('')
    try {
      const updated = await apiRequest(
        `/ai/retention/insights/${encodeURIComponent(insightId)}/feedback`,
        {
          method: 'POST',
          token,
          body: { feedback: feedback[insightId] || '' },
        }
      )
      setInsights((current) =>
        current.map((item) => (item.id === updated.id ? updated : item))
      )
      setFeedback((current) => ({ ...current, [insightId]: '' }))
    } catch (requestError) {
      setError(requestError.message || 'Could not save feedback.')
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">AI Assistant</h1>
          <p className="mt-1 text-sm text-slate-600">
            Read-only CRM answers and evidence-based recommendations. AI email
            drafts require review, approval, and a separate send action.
          </p>
        </div>
        {usage ? (
          <p className="rounded-lg bg-indigo-50 px-3 py-2 text-xs font-medium text-indigo-800">
            AI requests this month: {usage.requests_used} / {usage.requests_limit}
          </p>
        ) : null}
      </header>

      {error ? (
        <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      ) : null}

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div>
          <h2 className="text-base font-semibold text-slate-900">CRM Copilot</h2>
          <p className="mt-1 text-xs text-slate-500">
            Copilot can search approved CRM data only. It cannot change records or
            send messages.
          </p>
        </div>
        <form onSubmit={runCopilot} className="flex flex-col gap-2 sm:flex-row">
          <label htmlFor="copilot-query" className="sr-only">Ask Mentora</label>
          <input
            id="copilot-query"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Which students have attendance below 75%?"
            maxLength={1000}
            className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={busy || query.trim().length < 3}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
          >
            Ask Copilot
          </button>
        </form>
        {copilotResult ? (
          <div className="space-y-3">
            <p className="whitespace-pre-wrap text-sm text-slate-800">{copilotResult.answer}</p>
            {Object.keys(copilotResult.filters || {}).length ? (
              <p className="text-xs text-slate-500">
                Filters and tools: {JSON.stringify(copilotResult.filters)}
              </p>
            ) : null}
            {copilotResult.supporting_records?.length ? (
              <div className="overflow-x-auto rounded-lg border border-slate-200">
                <table className="min-w-full text-left text-xs">
                  <thead className="bg-slate-50 text-slate-500">
                    <tr>
                      {Object.keys(copilotResult.supporting_records[0]).map((key) => (
                        <th key={key} className="px-3 py-2 font-semibold">{key}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {copilotResult.supporting_records.map((record, index) => (
                      <tr key={`${record.id || record.fee_id || index}-${index}`} className="border-t border-slate-100">
                        {Object.entries(record).map(([key, value]) => (
                          <td key={key} className="max-w-56 px-3 py-2 text-slate-700">
                            {String(value ?? '—')}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
          </div>
        ) : null}
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Fee Assistant</h2>
          <p className="mt-1 text-xs text-slate-500">
            Answers use the selected student’s authorized fee records. AI cannot
            modify payments or mark fees paid.
          </p>
        </div>
        <label htmlFor="fee-student" className="block text-xs font-medium text-slate-700">
          Student
          <select
            id="fee-student"
            value={selectedStudentId}
            onChange={(event) => {
              setSelectedStudentId(event.target.value)
              setFeeAnswer(null)
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {students.map((student) => (
              <option key={student.id} value={student.id}>{student.student_name}</option>
            ))}
          </select>
        </label>
        <form onSubmit={askFeeQuestion} className="flex flex-col gap-2 sm:flex-row">
          <label htmlFor="fee-question" className="sr-only">Ask about fees</label>
          <input
            id="fee-question"
            value={feeQuestion}
            onChange={(event) => setFeeQuestion(event.target.value)}
            placeholder="What is currently outstanding?"
            maxLength={1000}
            className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={busy || !selectedStudentId || feeQuestion.trim().length < 3}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
          >
            Ask about fees
          </button>
        </form>
        {feeAnswer ? (
          <div className="rounded-lg bg-slate-50 p-4 space-y-2">
            <p className="whitespace-pre-wrap text-sm text-slate-800">{feeAnswer.answer}</p>
            <ul className="space-y-1">
              {feeAnswer.supporting_records.map((record) => (
                <li key={record.fee_id} className="text-xs text-slate-600">
                  {record.title}: {record.status}; paid {record.total_paid}; outstanding {record.outstanding_amount}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
        <div className="space-y-2">
          {fees.length ? fees.map((fee) => (
            <div key={fee.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-3">
              <p className="text-sm text-slate-700">
                {fee.title} · outstanding {fee.outstanding_amount}
              </p>
              <button
                type="button"
                onClick={() => createReminder(fee.id)}
                disabled={busy || fee.outstanding_amount <= 0}
                className="rounded-lg border border-indigo-200 px-3 py-1.5 text-xs font-semibold text-indigo-700 disabled:opacity-50"
              >
                Draft reminder
              </button>
            </div>
          )) : (
            <p className="text-xs text-slate-500">No fees found for this student.</p>
          )}
        </div>
        {emailDrafts.length ? (
          <div className="space-y-2 border-t border-slate-200 pt-4">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Recent fee email drafts
            </h3>
            {emailDrafts.map((item) => (
              <div key={item.id} className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs text-slate-600">
                  {item.subject} · {item.status}
                </p>
                <button
                  type="button"
                  onClick={() => setDraft(item)}
                  className="text-xs font-semibold text-indigo-700 underline"
                >
                  Review status
                </button>
              </div>
            ))}
          </div>
        ) : null}
        {draft ? (
          <AIEmailDraft
            key={draft.id}
            draft={draft}
            token={token}
            onChange={(updated) => {
              setDraft(updated)
              setEmailDrafts((current) =>
                current.map((item) => (item.id === updated.id ? updated : item))
              )
            }}
            onError={setError}
          />
        ) : null}
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Student retention indicators</h2>
            <p className="mt-1 text-xs text-amber-700">
              Heuristic indicators from attendance and test records, not validated predictions.
            </p>
          </div>
          <button
            type="button"
            onClick={generateInsights}
            disabled={busy}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 disabled:opacity-60"
          >
            Analyze recent records
          </button>
        </div>
        {insights.length ? insights.map((insight) => (
          <article key={insight.id} className="rounded-lg border border-slate-200 p-4 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-slate-900">{insight.student_name}</h3>
              <span className="text-xs font-medium uppercase text-amber-700">
                {insight.risk_level} heuristic indicator · {insight.heuristic_score}/100
              </span>
            </div>
            <p className="text-sm text-slate-700">{insight.recommendation}</p>
            <p className="text-xs text-slate-500">
              Evidence: {insight.evidence.indicators?.join(', ') || 'No indicator details'}
            </p>
            <div className="flex flex-col gap-2 sm:flex-row">
              <label htmlFor={`feedback-${insight.id}`} className="sr-only">Feedback</label>
              <input
                id={`feedback-${insight.id}`}
                value={feedback[insight.id] || ''}
                onChange={(event) => setFeedback((current) => ({
                  ...current,
                  [insight.id]: event.target.value,
                }))}
                placeholder="Share tutor feedback"
                maxLength={1000}
                className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <button
                type="button"
                onClick={() => submitFeedback(insight.id)}
                disabled={(feedback[insight.id] || '').trim().length < 2}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 disabled:opacity-50"
              >
                Save feedback
              </button>
            </div>
            {insight.feedback?.length ? (
              <p className="text-xs text-slate-500">Tutor feedback recorded: {insight.feedback.length}</p>
            ) : null}
          </article>
        )) : (
          <p className="text-sm text-slate-500">No retention indicators generated yet.</p>
        )}
      </section>
    </div>
  )
}
