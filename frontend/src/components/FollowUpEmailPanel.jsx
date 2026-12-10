import { useState } from 'react'
import { apiRequest } from '../lib/api'
import { AIEmailDraft } from './AIEmailDraft'

const TONES = [
  { value: 'warm', label: 'Warm' },
  { value: 'professional', label: 'Professional' },
  { value: 'brief', label: 'Brief' },
]

/**
 * Generates a parent follow-up email for a lead (with tone and optional
 * guidance for the AI) and shows the latest draft for review.
 */
export function FollowUpEmailPanel({ leadId, token, draft, onDraftChange }) {
  // Errors are shown inside the panel, next to the action that caused them,
  // rather than in the page banner far above.
  const [error, setError] = useState('')
  const onError = setError
  const [tone, setTone] = useState('warm')
  const [instructions, setInstructions] = useState('')
  const [showGuidance, setShowGuidance] = useState(false)
  const [generating, setGenerating] = useState(false)

  const generate = async () => {
    if (
      draft &&
      draft.status === 'draft' &&
      !window.confirm('Write a new draft? The current draft and any unsaved edits will be replaced.')
    ) {
      return
    }
    setGenerating(true)
    onError('')
    try {
      const created = await apiRequest(`/ai/leads/${leadId}/follow-up/drafts`, {
        method: 'POST',
        token,
        body: { tone, instructions: instructions.trim() || null },
      })
      onDraftChange(created)
    } catch (err) {
      onError(err.message || 'Failed to create a follow-up draft.')
    } finally {
      setGenerating(false)
    }
  }

  const hasActiveDraft = draft && draft.status !== 'sent'

  return (
    <div className="space-y-3">
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
        <div>
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
            Follow-up email to parent
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Written from this lead's trials and activity, addressed to the parent. You review and
            approve it before anything is sent.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="inline-flex rounded-lg border border-slate-300 bg-white p-0.5" role="group" aria-label="Email tone">
            {TONES.map((option) => (
              <button
                key={option.value}
                type="button"
                aria-pressed={tone === option.value}
                onClick={() => setTone(option.value)}
                className={`rounded-md px-3 py-1 text-xs font-semibold cursor-pointer ${
                  tone === option.value ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {option.label}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={() => setShowGuidance((value) => !value)}
            className="text-xs font-semibold text-indigo-700 hover:underline cursor-pointer"
          >
            {showGuidance ? 'Hide guidance' : '+ Add guidance'}
          </button>
        </div>

        {showGuidance ? (
          <label className="block text-xs font-medium text-slate-700">
            What should the email mention? (optional)
            <textarea
              value={instructions}
              onChange={(event) => setInstructions(event.target.value)}
              maxLength={500}
              rows={2}
              placeholder="e.g. Mention the new Saturday 10 AM batch and that seats are limited."
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal"
            />
            <span className="mt-1 block text-right font-normal text-slate-400">
              {instructions.length}/500
            </span>
          </label>
        ) : null}

        {error ? (
          <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </p>
        ) : null}

        <button
          type="button"
          onClick={generate}
          disabled={generating}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
        >
          {generating ? 'Writing draft…' : hasActiveDraft ? 'Regenerate draft' : 'Draft follow-up email'}
        </button>
      </section>

      {draft ? (
        <AIEmailDraft
          key={`${draft.id}-${draft.status}`}
          draft={draft}
          token={token}
          onChange={onDraftChange}
          onError={onError}
        />
      ) : null}
    </div>
  )
}
