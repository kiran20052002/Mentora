import { useState } from 'react'

const ACTIVITY_TYPES = [
  { value: 'note', label: 'Note' },
  { value: 'call', label: 'Call' },
  { value: 'email', label: 'Email' },
  { value: 'meeting', label: 'Meeting' },
  { value: 'trial_event', label: 'Trial Event' },
]

const TYPE_BADGES = {
  note: 'bg-slate-100 text-slate-700',
  call: 'bg-blue-50 text-blue-700',
  email: 'bg-indigo-50 text-indigo-700',
  meeting: 'bg-amber-50 text-amber-700',
  trial_event: 'bg-purple-50 text-purple-700',
  stage_change: 'bg-emerald-50 text-emerald-700',
}

export function ActivityTimeline({ activities, onAddActivity, loading }) {
  const [type, setType] = useState('note')
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await onAddActivity({
        type,
        title,
        description: description.trim() || null,
      })
      setTitle('')
      setDescription('')
    } catch (err) {
      setError(err.message || 'Failed to record activity.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="rounded-2xl bg-white p-6 shadow-sm border border-slate-200 space-y-6">
      <h2 className="text-lg font-semibold text-slate-900">Activity Timeline</h2>

      <form onSubmit={handleSubmit} className="space-y-3 rounded-xl bg-slate-50 p-4 border border-slate-200">
        {error ? (
          <div role="alert" className="text-xs text-red-600 font-medium">
            {error}
          </div>
        ) : null}

        <div className="grid gap-3 sm:grid-cols-3">
          <div>
            <label htmlFor="activity-type" className="block text-xs font-medium text-slate-700">
              Type
            </label>
            <select
              id="activity-type"
              value={type}
              onChange={(e) => setType(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            >
              {ACTIVITY_TYPES.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>

          <div className="sm:col-span-2">
            <label htmlFor="activity-title" className="block text-xs font-medium text-slate-700">
              Summary
            </label>
            <input
              id="activity-title"
              type="text"
              required
              minLength={2}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Called parent to confirm trial slot"
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label htmlFor="activity-desc" className="block text-xs font-medium text-slate-700">
            Details (optional)
          </label>
          <textarea
            id="activity-desc"
            rows={2}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Add notes from the interaction..."
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="rounded-lg bg-indigo-600 px-3 py-1.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
        >
          {submitting ? 'Saving...' : 'Log activity'}
        </button>
      </form>

      {loading ? (
        <p className="text-sm text-slate-500">Loading activities...</p>
      ) : activities.length === 0 ? (
        <p className="text-sm text-slate-500">No activities recorded yet.</p>
      ) : (
        <ol className="space-y-4">
          {activities.map((item) => (
            <li
              key={item.id}
              className="border-l-2 border-indigo-200 pl-4 py-1 space-y-1"
            >
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                    TYPE_BADGES[item.type] || 'bg-slate-100 text-slate-700'
                  }`}
                >
                  {item.type.replace('_', ' ')}
                </span>
                <span className="text-sm font-semibold text-slate-900">
                  {item.title}
                </span>
              </div>
              {item.description ? (
                <p className="text-sm text-slate-600">{item.description}</p>
              ) : null}
              <p className="text-xs text-slate-400">
                {item.created_by_name} · {new Date(item.created_at).toLocaleString()}
              </p>
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}
