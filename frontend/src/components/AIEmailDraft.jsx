import { useState } from 'react'
import { apiRequest } from '../lib/api'

export function AIEmailDraft({ draft, token, onChange, onError }) {
  const [subject, setSubject] = useState(draft.subject)
  const [body, setBody] = useState(draft.body)
  const [busy, setBusy] = useState(false)

  const run = async (operation) => {
    setBusy(true)
    onError('')
    try {
      const updated = await operation()
      onChange(updated)
    } catch (error) {
      onError(error.message || 'Email draft action failed.')
    } finally {
      setBusy(false)
    }
  }

  const save = () =>
    run(() =>
      apiRequest(`/ai/drafts/${draft.id}`, {
        method: 'PATCH',
        token,
        body: { subject, body },
      })
    )

  const approve = () =>
    run(async () => {
      if (draft.status === 'draft') {
        await apiRequest(`/ai/drafts/${draft.id}`, {
          method: 'PATCH',
          token,
          body: { subject, body },
        })
      }
      return apiRequest(`/ai/drafts/${draft.id}/approve`, {
        method: 'POST',
        token,
      })
    })

  const send = () => {
    if (!window.confirm(`Send the approved email to ${draft.recipient_email}?`)) {
      return
    }
    return run(async () => {
      try {
        return await apiRequest(`/ai/drafts/${draft.id}/send`, {
          method: 'POST',
          token,
        })
      } catch (error) {
        const latest = await apiRequest(`/ai/drafts/${draft.id}`, { token })
        onChange(latest)
        throw error
      }
    })
  }

  return (
    <section className="rounded-2xl border border-indigo-200 bg-white p-5 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-slate-900">
          Review email draft
        </h3>
        <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700">
          {draft.status}
        </span>
      </div>
      <p className="text-xs text-slate-600">To: {draft.recipient_email}</p>
      <label className="block text-xs font-medium text-slate-700">
        Subject
        <input
          value={subject}
          disabled={draft.status !== 'draft' || busy}
          onChange={(event) => setSubject(event.target.value)}
          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal"
        />
      </label>
      <label className="block text-xs font-medium text-slate-700">
        Email body
        <textarea
          value={body}
          disabled={draft.status !== 'draft' || busy}
          onChange={(event) => setBody(event.target.value)}
          rows={7}
          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal"
        />
      </label>
      {draft.delivery_error ? (
        <p role="alert" className="text-xs text-rose-700">
          Delivery failed ({draft.delivery_error}). Review and approve again to retry.
        </p>
      ) : null}
      <div className="flex flex-wrap gap-2">
        {draft.status === 'draft' || draft.status === 'failed' ? (
          <>
            <button
              type="button"
              onClick={save}
              disabled={busy || draft.status !== 'draft'}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 disabled:opacity-60"
            >
              Save edits
            </button>
            <button
              type="button"
              onClick={approve}
              disabled={busy || !subject.trim() || !body.trim()}
              className="rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white disabled:opacity-60"
            >
              Approve email
            </button>
          </>
        ) : null}
        {draft.status === 'approved' ? (
          <button
            type="button"
            onClick={send}
            disabled={busy}
            className="rounded-lg bg-emerald-600 px-3 py-2 text-sm font-semibold text-white disabled:opacity-60"
          >
            Send approved email
          </button>
        ) : null}
      </div>
      {draft.status === 'approved' ? (
        <p className="text-xs text-amber-700">
          Approval is recorded. Sending requires a separate confirmation action.
        </p>
      ) : null}
    </section>
  )
}
