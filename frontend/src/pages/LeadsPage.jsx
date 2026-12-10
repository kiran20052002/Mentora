import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { StageBadge } from '../components/StageBadge'
import { useAuth } from '../context/AuthContext'
import { apiRequest, fetchAllPages } from '../lib/api'
import { LEAD_STAGES } from '../lib/leadStages'
import { useDebouncedValue } from '../lib/useDebouncedValue'

const PAGE_SIZE = 10
const SOURCES = [
  { value: 'website', label: 'Website' },
  { value: 'referral', label: 'Referral' },
  { value: 'walk_in', label: 'Walk-in' },
  { value: 'social_media', label: 'Social Media' },
  { value: 'phone', label: 'Phone' },
  { value: 'other', label: 'Other' },
]
const SOURCE_LABELS = Object.fromEntries(SOURCES.map((s) => [s.value, s.label]))
const SORTS = [
  { value: 'newest', label: 'Newest first' },
  { value: 'oldest', label: 'Oldest first' },
  { value: 'updated', label: 'Recently updated' },
  { value: 'name', label: 'Student name (A–Z)' },
]
const EMPTY_FORM = {
  studentName: '',
  grade: '',
  subject: '',
  source: 'website',
  preferredBatch: '',
  notes: '',
}

function formatAdded(value) {
  const date = new Date(value)
  const days = Math.floor((Date.now() - date.getTime()) / 86_400_000)
  if (days <= 0) return 'Today'
  if (days === 1) return 'Yesterday'
  if (days < 7) return `${days} days ago`
  return date.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}

export function LeadsPage() {
  const { token } = useAuth()
  // Filters live in the URL so they survive opening a lead and coming back,
  // and a filtered list can be bookmarked or shared.
  const [searchParams, setSearchParams] = useSearchParams()
  const stageFilter = searchParams.get('stage') || ''
  const sourceFilter = searchParams.get('source') || ''
  const sort = searchParams.get('sort') || 'newest'
  const page = Math.max(1, Number(searchParams.get('page')) || 1)
  const urlSearch = searchParams.get('q') || ''

  const [search, setSearch] = useState(urlSearch)
  const debouncedSearch = useDebouncedValue(search.trim())

  const [leads, setLeads] = useState([])
  const [total, setTotal] = useState(0)
  const [totalPages, setTotalPages] = useState(1)
  const [stageCounts, setStageCounts] = useState({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  const [contacts, setContacts] = useState([])
  const [contactsLoaded, setContactsLoaded] = useState(false)
  const [contactQuery, setContactQuery] = useState('')
  // "/leads?new=1&contact_id=..." (from a contact page) opens the form pre-filled.
  const [showForm, setShowForm] = useState(() => searchParams.get('new') === '1')
  const [contactId, setContactId] = useState(() => searchParams.get('contact_id') || '')
  const [form, setForm] = useState(EMPTY_FORM)
  const [formError, setFormError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [createdLead, setCreatedLead] = useState(null)

  const updateParams = (changes, { resetPage = true } = {}) => {
    setSearchParams(
      (current) => {
        const next = new URLSearchParams(current)
        Object.entries(changes).forEach(([key, value]) => {
          if (value) next.set(key, String(value))
          else next.delete(key)
        })
        if (resetPage) next.delete('page')
        return next
      },
      { replace: true }
    )
  }

  // Push the debounced search box into the URL.
  useEffect(() => {
    if (debouncedSearch !== urlSearch) updateParams({ q: debouncedSearch })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch])

  useEffect(() => {
    // `active` drops responses that arrive after a newer filter/page was requested.
    let active = true
    setLoading(true)
    const params = new URLSearchParams({ page: String(page), limit: String(PAGE_SIZE), sort })
    if (urlSearch) params.set('search', urlSearch)
    if (stageFilter) params.set('stage', stageFilter)
    if (sourceFilter) params.set('source', sourceFilter)
    apiRequest(`/leads?${params.toString()}`, { token })
      .then((data) => {
        if (!active) return
        setLeads(data.items)
        setTotal(data.total)
        setTotalPages(data.total_pages)
        setStageCounts(data.stage_counts || {})
        setError('')
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load leads.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [token, page, sort, urlSearch, stageFilter, sourceFilter, refreshKey])

  useEffect(() => {
    let active = true
    fetchAllPages('/contacts?archived=false', { token })
      .then((items) => {
        if (!active) return
        items.sort((a, b) => a.parent_name.localeCompare(b.parent_name))
        setContacts(items)
        setContactId((prev) =>
          prev && items.some((c) => c.id === prev) ? prev : items[0]?.id || ''
        )
      })
      .catch(() => {
        // Non-fatal: the form explains that a contact is needed.
      })
      .finally(() => {
        if (active) setContactsLoaded(true)
      })
    return () => {
      active = false
    }
  }, [token])

  const visibleContacts = useMemo(() => {
    const q = contactQuery.trim().toLowerCase()
    if (!q) return contacts
    return contacts.filter(
      (c) =>
        c.id === contactId ||
        c.parent_name.toLowerCase().includes(q) ||
        c.phone.toLowerCase().includes(q) ||
        c.student_names.some((name) => name.toLowerCase().includes(q))
    )
  }, [contacts, contactQuery, contactId])

  const allCount = LEAD_STAGES.reduce((sum, stage) => sum + (stageCounts[stage] || 0), 0)
  const hasFilters = Boolean(urlSearch || stageFilter || sourceFilter || sort !== 'newest')
  const firstShown = total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1
  const lastShown = Math.min(total, page * PAGE_SIZE)

  const setField = (event) =>
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }))

  const closeForm = () => {
    setShowForm(false)
    setFormError('')
    if (searchParams.has('new') || searchParams.has('contact_id')) {
      updateParams({ new: '', contact_id: '' }, { resetPage: false })
    }
  }

  const handleCreate = async (event) => {
    event.preventDefault()
    setSubmitting(true)
    setFormError('')
    try {
      const created = await apiRequest('/leads', {
        method: 'POST',
        token,
        body: {
          contact_id: contactId,
          student_name: form.studentName.trim(),
          grade: form.grade.trim(),
          subject: form.subject.trim(),
          source: form.source,
          preferred_batch: form.preferredBatch.trim() || null,
          notes: form.notes.trim() || null,
        },
      })
      setForm(EMPTY_FORM)
      setContactQuery('')
      setCreatedLead(created)
      closeForm()
      // Show the new lead: newest first, no filters hiding it.
      setSearch('')
      setSearchParams({}, { replace: true })
      setRefreshKey((key) => key + 1)
    } catch (err) {
      setFormError(err.message || 'Failed to create lead.')
    } finally {
      setSubmitting(false)
    }
  }

  const clearFilters = () => {
    setSearch('')
    setSearchParams({}, { replace: true })
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Student Leads</h1>
          <p className="text-sm text-slate-600">
            Track prospective student inquiries ({allCount} total).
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
            onClick={() => {
              if (showForm) closeForm()
              else {
                setCreatedLead(null)
                setShowForm(true)
              }
            }}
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

      {createdLead ? (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
        >
          <span>
            Inquiry for <strong>{createdLead.student_name}</strong> added in the Inquiry stage.
          </span>
          <span className="flex gap-4 font-semibold">
            <Link to={`/leads/${createdLead.id}`} className="underline">
              Open lead
            </Link>
            <Link to={`/trials?lead_id=${createdLead.id}`} className="underline">
              Schedule a trial
            </Link>
            <button type="button" onClick={() => setCreatedLead(null)} className="cursor-pointer">
              Dismiss
            </button>
          </span>
        </div>
      ) : null}

      {showForm ? (
        <form
          onSubmit={handleCreate}
          className="rounded-2xl bg-white p-6 shadow-sm border border-slate-200 space-y-4"
        >
          <h2 className="text-lg font-semibold text-slate-900">New Student Inquiry</h2>
          {formError ? (
            <div role="alert" className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
              {formError}
            </div>
          ) : null}
          {!contactsLoaded ? (
            <p className="text-sm text-slate-500">Loading parent contacts...</p>
          ) : contacts.length === 0 ? (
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
                <div className="sm:col-span-2">
                  <div className="flex items-center justify-between">
                    <label htmlFor="lead-contact" className="block text-sm font-medium text-slate-700">
                      Parent contact
                    </label>
                    <Link to="/contacts" className="text-xs font-semibold text-indigo-600 hover:underline">
                      Parent not listed? Add a contact
                    </Link>
                  </div>
                  <div className="mt-1 grid gap-2 sm:grid-cols-[minmax(0,1fr)_2fr]">
                    {contacts.length > 8 ? (
                      <input
                        type="search"
                        aria-label="Find a parent contact"
                        value={contactQuery}
                        onChange={(e) => setContactQuery(e.target.value)}
                        placeholder="Find by name, phone, or child..."
                        className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                      />
                    ) : null}
                    <select
                      id="lead-contact"
                      required
                      value={contactId}
                      onChange={(e) => setContactId(e.target.value)}
                      className={`w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm ${
                        contacts.length > 8 ? '' : 'sm:col-span-2'
                      }`}
                    >
                      {visibleContacts.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.parent_name} ({c.phone})
                          {c.student_names.length ? ` · ${c.student_names.join(', ')}` : ''}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div>
                  <label htmlFor="lead-student" className="block text-sm font-medium text-slate-700">
                    Student name
                  </label>
                  <input
                    id="lead-student"
                    name="studentName"
                    type="text"
                    required
                    minLength={2}
                    list="lead-student-suggestions"
                    value={form.studentName}
                    onChange={setField}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    placeholder="Ananya Kulkarni"
                  />
                  {/* Suggest children already listed on the selected parent. */}
                  <datalist id="lead-student-suggestions">
                    {(contacts.find((c) => c.id === contactId)?.student_names || []).map((name) => (
                      <option key={name} value={name} />
                    ))}
                  </datalist>
                </div>

                <div>
                  <label htmlFor="lead-grade" className="block text-sm font-medium text-slate-700">
                    Grade
                  </label>
                  <input
                    id="lead-grade"
                    name="grade"
                    type="text"
                    required
                    value={form.grade}
                    onChange={setField}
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
                    name="subject"
                    type="text"
                    required
                    value={form.subject}
                    onChange={setField}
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
                    name="source"
                    value={form.source}
                    onChange={setField}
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
                    name="preferredBatch"
                    type="text"
                    value={form.preferredBatch}
                    onChange={setField}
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
                  name="notes"
                  rows={2}
                  value={form.notes}
                  onChange={setField}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <button
                type="submit"
                disabled={submitting || !contactId}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
              >
                {submitting ? 'Creating...' : 'Create lead'}
              </button>
            </>
          )}
        </form>
      ) : null}

      <div className="flex flex-wrap gap-2" role="group" aria-label="Filter by stage">
        {[{ value: '', label: 'All', count: allCount }, ...LEAD_STAGES.map((stage) => ({
          value: stage,
          label: stage,
          count: stageCounts[stage] || 0,
        }))].map((option) => {
          const selected = stageFilter === option.value
          return (
            <button
              key={option.label}
              type="button"
              aria-pressed={selected}
              onClick={() => updateParams({ stage: option.value })}
              className={`rounded-full border px-3 py-1 text-xs font-semibold cursor-pointer ${
                selected
                  ? 'border-indigo-600 bg-indigo-600 text-white'
                  : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
              }`}
            >
              {option.label}
              <span className={`ml-1.5 ${selected ? 'text-indigo-100' : 'text-slate-400'}`}>
                {option.count}
              </span>
            </button>
          )
        })}
      </div>

      <div className="flex flex-wrap gap-3">
        <input
          type="search"
          aria-label="Search leads"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search student, subject, grade, parent, or phone..."
          className="flex-1 min-w-60 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        />
        <select
          aria-label="Filter by source"
          value={sourceFilter}
          onChange={(e) => updateParams({ source: e.target.value })}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All sources</option>
          {SOURCES.map((s) => (
            <option key={s.value} value={s.value}>
              {s.label}
            </option>
          ))}
        </select>
        <select
          aria-label="Sort leads"
          value={sort}
          onChange={(e) => updateParams({ sort: e.target.value === 'newest' ? '' : e.target.value })}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          {SORTS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        {hasFilters ? (
          <button
            type="button"
            onClick={clearFilters}
            className="rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:text-slate-900 cursor-pointer"
          >
            Clear filters
          </button>
        ) : null}
      </div>

      <div className="overflow-x-auto rounded-2xl bg-white shadow-sm border border-slate-200">
        {loading && leads.length === 0 ? (
          <p className="p-6 text-sm text-slate-500">Loading leads...</p>
        ) : leads.length === 0 ? (
          <div className="p-6 text-sm text-slate-500">
            {hasFilters ? (
              <>
                No leads match these filters.{' '}
                <button type="button" onClick={clearFilters} className="font-semibold text-indigo-600 underline cursor-pointer">
                  Clear filters
                </button>
              </>
            ) : (
              'No leads yet. Use "+ New inquiry" to record your first student inquiry.'
            )}
          </div>
        ) : (
          <table className={`w-full text-left text-sm ${loading ? 'opacity-60' : ''}`} aria-busy={loading}>
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Student</th>
                <th className="px-4 py-3">Parent</th>
                <th className="px-4 py-3">Grade & Subject</th>
                <th className="px-4 py-3">Source</th>
                <th className="px-4 py-3">Stage</th>
                <th className="px-4 py-3">Added</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {leads.map((lead) => (
                <tr key={lead.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium text-indigo-600">
                    <Link to={`/leads/${lead.id}`} className="hover:underline">
                      {lead.student_name}
                    </Link>
                    {lead.preferred_batch ? (
                      <div className="text-xs font-normal text-slate-500">
                        Prefers {lead.preferred_batch}
                      </div>
                    ) : null}
                  </td>
                  <td className="px-4 py-3 text-slate-700">
                    <Link to={`/contacts/${lead.contact_id}`} className="hover:underline">
                      {lead.contact_name || '—'}
                    </Link>
                    {lead.contact_phone ? (
                      <div className="text-xs text-slate-500">{lead.contact_phone}</div>
                    ) : null}
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    {lead.grade} · {lead.subject}
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    {SOURCE_LABELS[lead.source] || lead.source}
                  </td>
                  <td className="px-4 py-3">
                    <StageBadge stage={lead.stage} />
                    {lead.stage === 'Lost' && lead.lost_reason ? (
                      <div className="mt-1 max-w-48 truncate text-xs text-rose-600" title={lead.lost_reason}>
                        {lead.lost_reason}
                      </div>
                    ) : null}
                  </td>
                  <td
                    className="px-4 py-3 whitespace-nowrap text-slate-500"
                    title={new Date(lead.created_at).toLocaleString()}
                  >
                    {formatAdded(lead.created_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-slate-600">
        <span>
          {total > 0 ? `Showing ${firstShown}–${lastShown} of ${total}` : 'No results'}
        </span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={page <= 1 || loading}
            onClick={() => updateParams({ page: page - 1 > 1 ? page - 1 : '' }, { resetPage: false })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 disabled:opacity-50 cursor-pointer"
          >
            Previous
          </button>
          <span>
            Page {page} of {totalPages}
          </span>
          <button
            type="button"
            disabled={page >= totalPages || loading}
            onClick={() => updateParams({ page: page + 1 }, { resetPage: false })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 disabled:opacity-50 cursor-pointer"
          >
            Next
          </button>
        </div>
      </div>
    </div>
  )
}
