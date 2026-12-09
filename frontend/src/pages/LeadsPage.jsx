import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { StageBadge } from '../components/StageBadge'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'

const STAGES = ['Inquiry', 'Qualified', 'Trial', 'Enrolled', 'Lost']
const SOURCES = [
  { value: 'website', label: 'Website' },
  { value: 'referral', label: 'Referral' },
  { value: 'walk_in', label: 'Walk-in' },
  { value: 'social_media', label: 'Social Media' },
  { value: 'phone', label: 'Phone' },
  { value: 'other', label: 'Other' },
]

export function LeadsPage() {
  const { token } = useAuth()
  const [leads, setLeads] = useState([])
  const [contacts, setContacts] = useState([])
  const [total, setTotal] = useState(0)
  const [totalPages, setTotalPages] = useState(1)
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [stageFilter, setStageFilter] = useState('')
  const [sourceFilter, setSourceFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [showForm, setShowForm] = useState(false)
  const [contactId, setContactId] = useState('')
  const [studentName, setStudentName] = useState('')
  const [grade, setGrade] = useState('')
  const [subject, setSubject] = useState('')
  const [source, setSource] = useState('website')
  const [preferredBatch, setPreferredBatch] = useState('')
  const [notes, setNotes] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const fetchLeads = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const params = new URLSearchParams({
        page: String(page),
        limit: '10',
      })
      if (search.trim()) params.set('search', search.trim())
      if (stageFilter) params.set('stage', stageFilter)
      if (sourceFilter) params.set('source', sourceFilter)

      const data = await apiRequest(`/leads?${params.toString()}`, { token })
      setLeads(data.items)
      setTotal(data.total)
      setTotalPages(data.total_pages)
    } catch (err) {
      setError(err.message || 'Failed to load leads.')
    } finally {
      setLoading(false)
    }
  }, [token, page, search, stageFilter, sourceFilter])

  const fetchContacts = useCallback(async () => {
    try {
      const data = await apiRequest('/contacts?limit=100&archived=false', { token })
      setContacts(data.items)
      if (data.items.length > 0) {
        setContactId((prev) => prev || data.items[0].id)
      }
    } catch {
      // Non-fatal
    }
  }, [token])

  useEffect(() => {
    fetchLeads()
  }, [fetchLeads])

  useEffect(() => {
    fetchContacts()
  }, [fetchContacts])

  const handleCreate = async (event) => {
    event.preventDefault()
    setSubmitting(true)
    setError('')
    try {
      await apiRequest('/leads', {
        method: 'POST',
        token,
        body: {
          contact_id: contactId,
          student_name: studentName,
          grade,
          subject,
          source,
          preferred_batch: preferredBatch.trim() || null,
          notes: notes.trim() || null,
        },
      })
      setStudentName('')
      setGrade('')
      setSubject('')
      setPreferredBatch('')
      setNotes('')
      setShowForm(false)
      setPage(1)
      await fetchLeads()
    } catch (err) {
      setError(err.message || 'Failed to create lead.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Student Leads</h1>
          <p className="text-sm text-slate-600">
            Track prospective student inquiries ({total} total).
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/pipeline"
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            Kanban Pipeline
          </Link>
          <button
            type="button"
            onClick={() => setShowForm((v) => !v)}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 cursor-pointer"
          >
            {showForm ? 'Close form' : '+ New inquiry'}
          </button>
        </div>
      </div>

      {error ? (
        <div role="alert" className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      ) : null}

      {showForm ? (
        <form
          onSubmit={handleCreate}
          className="rounded-2xl bg-white p-6 shadow-sm border border-slate-200 space-y-4"
        >
          <h2 className="text-lg font-semibold text-slate-900">New Student Inquiry</h2>
          {contacts.length === 0 ? (
            <p className="text-sm text-amber-700">
              Please{' '}
              <Link to="/contacts" className="font-semibold underline">
                create a parent contact
              </Link>{' '}
              before adding a lead.
            </p>
          ) : (
            <>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="lead-contact" className="block text-sm font-medium text-slate-700">
                    Parent contact
                  </label>
                  <select
                    id="lead-contact"
                    required
                    value={contactId}
                    onChange={(e) => setContactId(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    {contacts.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.parent_name} ({c.phone})
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="lead-student" className="block text-sm font-medium text-slate-700">
                    Student name
                  </label>
                  <input
                    id="lead-student"
                    type="text"
                    required
                    minLength={2}
                    value={studentName}
                    onChange={(e) => setStudentName(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    placeholder="Ananya Kulkarni"
                  />
                </div>

                <div>
                  <label htmlFor="lead-grade" className="block text-sm font-medium text-slate-700">
                    Grade
                  </label>
                  <input
                    id="lead-grade"
                    type="text"
                    required
                    value={grade}
                    onChange={(e) => setGrade(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    placeholder="Grade 11"
                  />
                </div>

                <div>
                  <label htmlFor="lead-subject" className="block text-sm font-medium text-slate-700">
                    Subject
                  </label>
                  <input
                    id="lead-subject"
                    type="text"
                    required
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    placeholder="Physics"
                  />
                </div>

                <div>
                  <label htmlFor="lead-source" className="block text-sm font-medium text-slate-700">
                    Inquiry source
                  </label>
                  <select
                    id="lead-source"
                    value={source}
                    onChange={(e) => setSource(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    {SOURCES.map((s) => (
                      <option key={s.value} value={s.value}>
                        {s.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="lead-batch" className="block text-sm font-medium text-slate-700">
                    Preferred batch (optional)
                  </label>
                  <input
                    id="lead-batch"
                    type="text"
                    value={preferredBatch}
                    onChange={(e) => setPreferredBatch(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    placeholder="Evening 5PM"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="lead-notes" className="block text-sm font-medium text-slate-700">
                  Notes
                </label>
                <textarea
                  id="lead-notes"
                  rows={2}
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
                {submitting ? 'Creating...' : 'Create lead'}
              </button>
            </>
          )}
        </form>
      ) : null}

      <div className="flex flex-wrap gap-3">
        <input
          type="search"
          aria-label="Search leads"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setPage(1)
          }}
          placeholder="Search student, subject, grade, or parent..."
          className="flex-1 min-w-60 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        />
        <select
          aria-label="Filter by stage"
          value={stageFilter}
          onChange={(e) => {
            setStageFilter(e.target.value)
            setPage(1)
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All stages</option>
          {STAGES.map((st) => (
            <option key={st} value={st}>
              {st}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter by source"
          value={sourceFilter}
          onChange={(e) => {
            setSourceFilter(e.target.value)
            setPage(1)
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All sources</option>
          {SOURCES.map((s) => (
            <option key={s.value} value={s.value}>
              {s.label}
            </option>
          ))}
        </select>
      </div>

      <div className="overflow-x-auto rounded-2xl bg-white shadow-sm border border-slate-200">
        {loading ? (
          <p className="p-6 text-sm text-slate-500">Loading leads...</p>
        ) : leads.length === 0 ? (
          <p className="p-6 text-sm text-slate-500">No leads found.</p>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Student</th>
                <th className="px-4 py-3">Parent</th>
                <th className="px-4 py-3">Grade & Subject</th>
                <th className="px-4 py-3">Source</th>
                <th className="px-4 py-3">Stage</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {leads.map((lead) => (
                <tr key={lead.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium text-indigo-600">
                    <Link to={`/leads/${lead.id}`} className="hover:underline">
                      {lead.student_name}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-slate-700">
                    <Link to={`/contacts/${lead.contact_id}`} className="hover:underline">
                      {lead.contact_name || '—'}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    {lead.grade} · {lead.subject}
                  </td>
                  <td className="px-4 py-3 text-slate-600 capitalize">
                    {lead.source.replace('_', ' ')}
                  </td>
                  <td className="px-4 py-3">
                    <StageBadge stage={lead.stage} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="flex items-center justify-between text-sm text-slate-600">
        <span>
          Page {page} of {totalPages}
        </span>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 disabled:opacity-50 cursor-pointer"
          >
            Previous
          </button>
          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 disabled:opacity-50 cursor-pointer"
          >
            Next
          </button>
        </div>
      </div>
    </div>
  )
}
