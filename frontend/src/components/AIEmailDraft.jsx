import { useState } from 'react'
import { apiRequest } from '../lib/api'

const STATUS_DISPLAY = {
  draft: { label: 'Draft', className: 'bg-slate-100 text-slate-700' },
  approved: { label: 'Approved · not sent', className: 'bg-amber-50 text-amber-800' },
  sending: { label: 'Sending…', className: 'bg-sky-50 text-sky-700' },
  sent: { label: 'Sent', className: 'bg-emerald-50 text-emerald-700' },
  failed: { label: 'Delivery failed', className: 'bg-rose-50 text-rose-700' },
}

function countWords(text) {
  const trimmed = text.trim()
  return trimmed ? trimmed.split(/\s+/).length : 0
}

/** Rows that fit the whole email without an inner scrollbar (within limits). */
function rowsFor(text) {
  const wrappedLines = text
    .split('\n')
    .reduce((sum, line) => sum + Math.max(1, Math.ceil(line.length / 90)), 0)
  return Math.min(28, Math.max(8, wrappedLines + 1))
}

export function AIEmailDraft({ draft, token, onChange, onError }) {
  const [subject, setSubject] = useState(draft.subject)
  const [body, setBody] = useState(draft.body)
  const [busy, setBusy] = useState(false)
  const [copied, setCopied] = useState(false)

  const editable = draft.status === 'draft'
  const dirty = subject !== draft.subject || body !== draft.body
  const status = STATUS_DISPLAY[draft.status] || STATUS_DISPLAY.draft

  const run = async (operation) => {
    setBusy(true)
    onError('')
    try {
      const updated = await operation()
      onChange(updated)
      setSubject(updated.subject)
      setBody(updated.body)
    } catch (error) {
      onError(error.message || 'Email draft action failed.')
    } finally {
      setBusy(false)
    }
  }

  const saveEdits = () =>
    apiRequest(`/ai/drafts/${draft.id}`, {
      method: 'PATCH',
      token,
      body: { subject, body },
    })

  const save = () => run(saveEdits)

  const approve = () =>
    run(async () => {
      if (editable && dirty) await saveEdits()
      return apiRequest(`/ai/drafts/${draft.id}/approve`, {
        method: 'POST',
        token,
      })
    })

  const reopen = () =>
    run(() =>
      apiRequest(`/ai/drafts/${draft.id}/reopen`, {
        method: 'POST',
        token,
      })
    )

  const send = () => {
    if (!window.confirm(`Send this email to ${draft.recipient_email} now?`)) {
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

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(`Subject: ${subject}\n\n${body}`)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 2000)
    } catch {
      onError('Could not copy to the clipboard. Select the text and copy it manually.')
    }
  }

  return (
    <section className="rounded-2xl border border-indigo-200 bg-white p-5 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-slate-900">
          {editable ? 'Review email draft' : 'Email'}
        </h3>
        <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${status.className}`}>
          {status.label}
        </span>
      </div>

      <dl className="grid gap-1 text-xs text-slate-600 sm:grid-cols-2">
        <div>
          <dt className="inline font-medium text-slate-700">To: </dt>
          <dd className="inline">{draft.recipient_email}</dd>
        </div>
        <div className="sm:text-right">
          <dt className="inline font-medium text-slate-700">
            {draft.status === 'sent' ? 'Sent: ' : 'Drafted: '}
          </dt>
          <dd className="inline">
            {new Date(
              draft.status === 'sent' && draft.delivered_at ? draft.delivered_at : draft.created_at
            ).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })}
          </dd>
        </div>
      </dl>

      <label className="block text-xs font-medium text-slate-700">
        Subject
        <input
          value={subject}
          disabled={!editable || busy}
          maxLength={200}
          onChange={(event) => setSubject(event.target.value)}
          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal disabled:bg-slate-50 disabled:text-slate-700"
        />
      </label>
      <label className="block text-xs font-medium text-slate-700">
        <span className="flex items-center justify-between">
          Email body
          <span className="font-normal text-slate-500">{countWords(body)} words</span>
        </span>
        <textarea
          value={body}
          disabled={!editable || busy}
          maxLength={8000}
          onChange={(event) => setBody(event.target.value)}
          rows={rowsFor(body)}
          className="mt-1 w-full resize-y rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal leading-relaxed disabled:bg-slate-50 disabled:text-slate-700"
        />
      </label>

      {draft.delivery_error ? (
        <p role="alert" className="text-xs text-rose-700">
          Delivery failed ({draft.delivery_error}). Edit the email or approve it again to retry.
        </p>
      ) : null}
      {draft.status === 'approved' ? (
        <p className="text-xs text-amber-700">
          Approved but not sent yet. Sending asks for one more confirmation.
        </p>
      ) : null}

      <div className="flex flex-wrap items-center gap-2">
        {editable ? (
          <>
            <button
              type="button"
              onClick={approve}
              disabled={busy || subject.trim().length < 2 || body.trim().length < 2}
              className="rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white disabled:opacity-60"
            >
              {dirty ? 'Save & approve' : 'Approve email'}
            </button>
            <button
              type="button"
              onClick={save}
              disabled={busy || !dirty}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 disabled:opacity-50"
            >
              Save edits
            </button>
            {dirty ? (
              <button
                type="button"
                onClick={() => {
                  setSubject(draft.subject)
                  setBody(draft.body)
                }}
                disabled={busy}
                className="px-2 py-2 text-sm font-medium text-slate-500 hover:text-slate-800"
              >
                Undo changes
              </button>
            ) : null}
          </>
        ) : null}
        {draft.status === 'approved' ? (
          <button
            type="button"
            onClick={send}
            disabled={busy}
            className="rounded-lg bg-emerald-600 px-3 py-2 text-sm font-semibold text-white disabled:opacity-60"
          >
            Send email
          </button>
        ) : null}
        {draft.status === 'approved' || draft.status === 'failed' ? (
          <button
            type="button"
            onClick={reopen}
            disabled={busy}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 disabled:opacity-60"
          >
            Edit again
          </button>
        ) : null}
        <button
          type="button"
          onClick={copy}
          className="ml-auto rounded-lg px-2 py-2 text-sm font-medium text-indigo-700 hover:text-indigo-900"
        >
          {copied ? 'Copied ✓' : 'Copy text'}
        </button>
        {dirty && editable ? (
          <span className="w-full text-xs text-amber-700">You have unsaved changes.</span>
        ) : null}
      </div>
    </section>
  )
}
