import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ActivityTimeline } from '../components/ActivityTimeline'
import { StageBadge } from '../components/StageBadge'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'

export function ContactDetailPage() {
  const { contactId } = useParams()
  const { token } = useAuth()

  const [contact, setContact] = useState(null)
  const [leads, setLeads] = useState([])
  const [activities, setActivities] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadData = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [contactData, leadsData, activityData] = await Promise.all([
        apiRequest(`/contacts/${contactId}`, { token }),
        apiRequest(`/leads?contact_id=${contactId}&limit=50`, { token }),
        apiRequest(`/contacts/${contactId}/activities`, { token }),
      ])
      setContact(contactData)
      setLeads(leadsData.items)
      setActivities(activityData)
    } catch (err) {
      setError(err.message || 'Failed to load contact details.')
    } finally {
      setLoading(false)
    }
  }, [contactId, token])

  useEffect(() => {
    loadData()
  }, [loadData])

  const handleArchiveToggle = async () => {
    if (!contact) return
    const updated = await apiRequest(`/contacts/${contact.id}`, {
      method: 'PATCH',
      token,
      body: { is_archived: !contact.is_archived },
    })
    setContact(updated)
  }

  const handleAddActivity = async (payload) => {
    const created = await apiRequest(`/contacts/${contactId}/activities`, {
      method: 'POST',
      token,
      body: payload,
    })
    setActivities((prev) => [created, ...prev])
  }

  if (loading) {
    return <p className="text-sm text-slate-500">Loading contact...</p>
  }

  if (error || !contact) {
    return (
      <div className="space-y-4">
        <div role="alert" className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
          {error || 'Contact not found.'}
        </div>
        <Link to="/contacts" className="text-sm font-semibold text-indigo-600">
          ← Back to contacts
        </Link>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link to="/contacts" className="text-xs font-semibold text-indigo-600 hover:underline">
            ← All Contacts
          </Link>
          <h1 className="mt-1 text-2xl font-bold text-slate-900">{contact.parent_name}</h1>
          <p className="text-sm text-slate-600">
            {contact.phone} {contact.email ? `· ${contact.email}` : ''}
          </p>
        </div>

        <button
          type="button"
          onClick={handleArchiveToggle}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
        >
          {contact.is_archived ? 'Restore contact' : 'Archive contact'}
        </button>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6">
          <div className="rounded-2xl bg-white p-6 shadow-sm border border-slate-200 space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
              Students & Notes
            </h2>
            <div>
              <p className="text-xs font-medium text-slate-500">Associated Students</p>
              <p className="mt-1 text-sm text-slate-900">
                {contact.student_names.length > 0
                  ? contact.student_names.join(', ')
                  : 'None listed'}
              </p>
            </div>
            <div>
              <p className="text-xs font-medium text-slate-500">Notes</p>
              <p className="mt-1 text-sm text-slate-700">{contact.notes || '—'}</p>
            </div>
          </div>

          <div className="rounded-2xl bg-white p-6 shadow-sm border border-slate-200 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                Linked Leads ({leads.length})
              </h2>
              <Link to="/leads" className="text-xs font-semibold text-indigo-600 hover:underline">
                Manage leads
              </Link>
            </div>
            {leads.length === 0 ? (
              <p className="text-sm text-slate-500">No leads linked yet.</p>
            ) : (
              <ul className="space-y-2">
                {leads.map((lead) => (
                  <li
                    key={lead.id}
                    className="flex items-center justify-between rounded-lg border border-slate-200 p-3"
                  >
                    <div>
                      <Link
                        to={`/leads/${lead.id}`}
                        className="text-sm font-semibold text-indigo-600 hover:underline"
                      >
                        {lead.student_name}
                      </Link>
                      <p className="text-xs text-slate-500">
                        {lead.grade} · {lead.subject}
                      </p>
                    </div>
                    <StageBadge stage={lead.stage} />
                  </li>
                ))}
              </ul>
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
