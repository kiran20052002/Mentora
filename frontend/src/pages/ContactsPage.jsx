import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'
import { useDebouncedValue } from '../lib/useDebouncedValue'

export function ContactsPage() {
  const { token } = useAuth()
  const [contacts, setContacts] = useState([])
  const [total, setTotal] = useState(0)
  const [totalPages, setTotalPages] = useState(1)
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [archivedFilter, setArchivedFilter] = useState('false')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [showForm, setShowForm] = useState(false)
  const [parentName, setParentName] = useState('')
  const [email, setEmail] = useState('')
  const [phone, setPhone] = useState('')
  const [studentNames, setStudentNames] = useState('')
  const [notes, setNotes] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [refreshKey, setRefreshKey] = useState(0)
  const debouncedSearch = useDebouncedValue(search.trim())

  useEffect(() => {
    // `active` drops responses that arrive after a newer search/page was requested.
    let active = true
    setLoading(true)
    const params = new URLSearchParams({
      page: String(page),
      limit: '10',
      archived: archivedFilter,
    })
    if (debouncedSearch) params.set('search', debouncedSearch)
    apiRequest(`/contacts?${params.toString()}`, { token })
      .then((data) => {
        if (!active) return
        setContacts(data.items)
        setTotal(data.total)
        setTotalPages(data.total_pages)
        setError('')
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load contacts.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [token, page, archivedFilter, debouncedSearch, refreshKey])

  const handleCreate = async (event) => {
    event.preventDefault()
    setSubmitting(true)
    setError('')
    try {
      const parsedStudents = studentNames
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean)
      await apiRequest('/contacts', {
        method: 'POST',
        token,
        body: {
          parent_name: parentName,
          email: email.trim() || null,
          phone,
          student_names: parsedStudents,
          notes: notes.trim() || null,
        },
      })
      setParentName('')
      setEmail('')
      setPhone('')
      setStudentNames('')
      setNotes('')
      setShowForm(false)
      setPage(1)
      setRefreshKey((key) => key + 1)
    } catch (err) {
      setError(err.message || 'Failed to create contact.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Parent Contacts</h1>
          <p className="text-sm text-slate-600">
            Manage parents, guardians, and associated students ({total} total).
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm((v) => !v)}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 cursor-pointer"
        >
          {showForm ? 'Close form' : '+ Add contact'}
        </button>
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
          <h2 className="text-lg font-semibold text-slate-900">New Parent Contact</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="parent-name" className="block text-sm font-medium text-slate-700">
                Parent name
              </label>
              <input
                id="parent-name"
                type="text"
                required
                minLength={2}
                value={parentName}
                onChange={(e) => setParentName(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                placeholder="Meera Nair"
              />
            </div>
            <div>
              <label htmlFor="contact-phone" className="block text-sm font-medium text-slate-700">
                Phone
              </label>
              <input
                id="contact-phone"
                type="text"
                required
                minLength={5}
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                placeholder="+91-9876543210"
              />
            </div>
            <div>
              <label htmlFor="contact-email" className="block text-sm font-medium text-slate-700">
                Email (optional)
              </label>
              <input
                id="contact-email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                placeholder="meera@example.com"
              />
            </div>
            <div>
              <label htmlFor="student-names" className="block text-sm font-medium text-slate-700">
                Students (comma-separated)
              </label>
              <input
                id="student-names"
                type="text"
                value={studentNames}
                onChange={(e) => setStudentNames(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                placeholder="Rohan Nair, Diya Nair"
              />
            </div>
          </div>
          <div>
            <label htmlFor="contact-notes" className="block text-sm font-medium text-slate-700">
              Notes
            </label>
            <textarea
              id="contact-notes"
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
            {submitting ? 'Creating...' : 'Save contact'}
          </button>
        </form>
      ) : null}

      <div className="flex flex-wrap gap-3">
        <input
          type="search"
          aria-label="Search contacts"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setPage(1)
          }}
          placeholder="Search by parent name, email, phone, or student..."
          className="flex-1 min-w-60 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        />
        <select
          aria-label="Filter archived contacts"
          value={archivedFilter}
          onChange={(e) => {
            setArchivedFilter(e.target.value)
            setPage(1)
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="false">Active</option>
          <option value="true">Archived</option>
        </select>
      </div>

      <div className="overflow-x-auto rounded-2xl bg-white shadow-sm border border-slate-200">
        {loading ? (
          <p className="p-6 text-sm text-slate-500">Loading contacts...</p>
        ) : contacts.length === 0 ? (
          <p className="p-6 text-sm text-slate-500">No contacts found.</p>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Parent</th>
                <th className="px-4 py-3">Phone</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Students</th>
                <th className="px-4 py-3">Leads</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {contacts.map((contact) => (
                <tr key={contact.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium text-indigo-600">
                    <Link to={`/contacts/${contact.id}`} className="hover:underline">
                      {contact.parent_name}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-slate-700">{contact.phone}</td>
                  <td className="px-4 py-3 text-slate-600">{contact.email || '—'}</td>
                  <td className="px-4 py-3 text-slate-600">
                    {contact.student_names.length > 0
                      ? contact.student_names.join(', ')
                      : '—'}
                  </td>
                  <td className="px-4 py-3 text-slate-700">{contact.lead_count}</td>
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
