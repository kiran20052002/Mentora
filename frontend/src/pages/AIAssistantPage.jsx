import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { AIFormattedText } from '../components/AIFormattedText'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'

// Questions are sent straight away. Actions change data (send reminders,
// create alerts), so they are only placed in the composer for the user to send.
const SUGGESTION_GROUPS = [
  {
    title: 'Admissions',
    kind: 'question',
    items: [
      'Which leads need follow-up this week?',
      'Which trials are scheduled this week?',
      'How many leads are in each pipeline stage?',
    ],
  },
  {
    title: 'Institute',
    kind: 'question',
    items: [
      'Give me an overview of this month’s key numbers.',
      'Which batches still have seats available?',
    ],
  },
  {
    title: 'Students',
    kind: 'question',
    items: [
      'Which students have attendance below 75%?',
      'Which students may need retention attention?',
    ],
  },
  {
    title: 'Fees',
    kind: 'question',
    items: ['Show the students with outstanding fees.'],
  },
  {
    title: 'Actions',
    kind: 'action',
    items: [
      'Process due reminders.',
      'Generate low-attendance alerts.',
      'Generate the weekly institute summary.',
    ],
  },
]

const MIN_LENGTH = 3

let messageCounter = 0
const nextMessageId = () => `m${(messageCounter += 1)}`

function startOfDay(date) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime()
}

function historyGroup(iso) {
  const days = Math.round((startOfDay(new Date()) - startOfDay(new Date(iso))) / 86400000)
  if (days <= 0) return 'Today'
  if (days === 1) return 'Yesterday'
  if (days < 7) return 'Previous 7 days'
  if (days < 30) return 'Previous 30 days'
  return 'Older'
}

function shortTime(iso) {
  const date = new Date(iso)
  return historyGroup(iso) === 'Today'
    ? date.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })
    : date.toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
}

function humanizeTool(name) {
  return name.replace(/_/g, ' ').replace(/^\w/, (letter) => letter.toUpperCase())
}

function AgentMessage({ message }) {
  const [copied, setCopied] = useState(false)
  const result = message.result
  const tools = result.tools_used || []

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(result.answer)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 2000)
    } catch {
      // Clipboard can be blocked by the browser; the text is still selectable.
    }
  }

  return (
    <div className="flex gap-3">
      <div className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-xs font-bold text-white">
        M
      </div>
      <div className="min-w-0 max-w-[90%] flex-1">
        <div className="rounded-2xl rounded-tl-md border border-slate-200 bg-white px-4 py-3 shadow-sm">
          <AIFormattedText text={result.answer} />
        </div>
        <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 px-1 text-xs text-slate-500">
          <button type="button" onClick={copy} className="font-medium hover:text-slate-800 cursor-pointer">
            {copied ? 'Copied ✓' : 'Copy'}
          </button>
          {tools.length ? (
            <details className="group">
              <summary className="cursor-pointer list-none font-medium hover:text-slate-800">
                Checked {tools.length} {tools.length === 1 ? 'source' : 'sources'}
                <span className="ml-1 inline-block transition-transform group-open:rotate-90">›</span>
              </summary>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {tools.map((tool) => (
                  <span key={tool} className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
                    {humanizeTool(tool)}
                  </span>
                ))}
              </div>
            </details>
          ) : null}
        </div>
      </div>
    </div>
  )
}

export function AIAssistantPage() {
  const { token } = useAuth()
  const location = useLocation()
  // Where the user opened the agent from; kept even as ?c= changes.
  const [returnTo] = useState(() => {
    const from = location.state?.from
    return typeof from === 'string' && from.startsWith('/') && !from.startsWith('/ai')
      ? from
      : '/dashboard'
  })
  const [searchParams, setSearchParams] = useSearchParams()
  const requestedSessionId = searchParams.get('c')

  const [agentQuery, setAgentQuery] = useState('')
  const [conversation, setConversation] = useState([])
  const [sessions, setSessions] = useState([])
  const [sessionsLoading, setSessionsLoading] = useState(true)
  const [activeSessionId, setActiveSessionId] = useState(null)
  const [loadingSession, setLoadingSession] = useState(false)
  const [historyFilter, setHistoryFilter] = useState('')
  const [historyOpen, setHistoryOpen] = useState(false)
  const [renamingId, setRenamingId] = useState(null)
  const [renameValue, setRenameValue] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const bottomRef = useRef(null)
  const inputRef = useRef(null)
  const activeSessionRef = useRef(null)
  const loadRequestRef = useRef(0)

  const setActive = (sessionId) => {
    activeSessionRef.current = sessionId
    setActiveSessionId(sessionId)
  }

  const refreshSessions = () =>
    apiRequest('/ai/sessions', { token })
      .then(setSessions)
      .catch(() => {})

  useEffect(() => {
    let active = true
    setSessionsLoading(true)
    apiRequest('/ai/sessions', { token })
      .then((data) => {
        if (active) setSessions(data)
      })
      .catch((requestError) => {
        if (active) setError(requestError.message || 'Failed to load your conversations.')
      })
      .finally(() => {
        if (active) setSessionsLoading(false)
      })
    return () => {
      active = false
    }
  }, [token])

  // The open conversation lives in the URL (?c=…) so a refresh or a shared
  // link reopens it, and the browser Back button moves between conversations.
  useEffect(() => {
    if (!requestedSessionId) {
      if (activeSessionRef.current) {
        setActive(null)
        setConversation([])
      }
      return
    }
    if (requestedSessionId === activeSessionRef.current) return

    const requestId = (loadRequestRef.current += 1)
    setActive(requestedSessionId)
    setLoadingSession(true)
    setError('')
    apiRequest(`/ai/sessions/${encodeURIComponent(requestedSessionId)}`, { token })
      .then((detail) => {
        if (loadRequestRef.current !== requestId) return
        setConversation(
          detail.messages.map((message) =>
            message.role === 'agent'
              ? { id: message.id, role: 'agent', result: { answer: message.text } }
              : { id: message.id, role: 'user', text: message.text },
          ),
        )
      })
      .catch((requestError) => {
        if (loadRequestRef.current !== requestId) return
        setActive(null)
        setConversation([])
        setError(requestError.message || 'Failed to open the conversation.')
      })
      .finally(() => {
        if (loadRequestRef.current === requestId) setLoadingSession(false)
      })
  }, [requestedSessionId, token])

  useEffect(() => {
    if (typeof bottomRef.current?.scrollIntoView === 'function') {
      bottomRef.current.scrollIntoView({ behavior: 'smooth', block: 'end' })
    }
  }, [conversation, busy])

  // Grow the composer with its content, up to a limit.
  useEffect(() => {
    const element = inputRef.current
    if (!element) return
    element.style.height = 'auto'
    element.style.height = `${Math.min(element.scrollHeight, 180)}px`
  }, [agentQuery])

  const openSession = (sessionId) => {
    setHistoryOpen(false)
    if (sessionId === activeSessionRef.current) return
    setSearchParams({ c: sessionId })
  }

  const startNewChat = () => {
    // Nothing is stored until the first message is sent, so empty
    // conversations never pile up in history.
    loadRequestRef.current += 1
    setActive(null)
    setConversation([])
    setAgentQuery('')
    setError('')
    setHistoryOpen(false)
    setLoadingSession(false)
    if (requestedSessionId) setSearchParams({})
    window.setTimeout(() => inputRef.current?.focus(), 0)
  }

  const deleteSession = async (session) => {
    if (!window.confirm(`Delete "${session.title}"? This cannot be undone.`)) return
    try {
      await apiRequest(`/ai/sessions/${encodeURIComponent(session.id)}`, {
        method: 'DELETE',
        token,
      })
      setSessions((current) => current.filter((item) => item.id !== session.id))
      if (activeSessionRef.current === session.id) startNewChat()
    } catch (requestError) {
      setError(requestError.message || 'Failed to delete the conversation.')
    }
  }

  const beginRename = (session) => {
    setRenamingId(session.id)
    setRenameValue(session.title)
  }

  const submitRename = async () => {
    const sessionId = renamingId
    const title = renameValue.trim()
    setRenamingId(null)
    const previous = sessions.find((item) => item.id === sessionId)
    if (!previous || !title || title === previous.title) return
    setSessions((current) =>
      current.map((item) => (item.id === sessionId ? { ...item, title } : item)),
    )
    try {
      await apiRequest(`/ai/sessions/${encodeURIComponent(sessionId)}`, {
        method: 'PATCH',
        token,
        body: { title },
      })
    } catch (requestError) {
      setSessions((current) =>
        current.map((item) => (item.id === sessionId ? previous : item)),
      )
      setError(requestError.message || 'Failed to rename the conversation.')
    }
  }

  const send = async (text) => {
    const request = text.trim()
    if (request.length < MIN_LENGTH || busy) return

    const userMessage = { id: nextMessageId(), role: 'user', text: request }
    setBusy(true)
    setError('')
    setConversation((current) => [...current, userMessage])
    setAgentQuery('')

    try {
      let sessionId = activeSessionRef.current
      if (!sessionId) {
        const session = await apiRequest('/ai/sessions', { method: 'POST', token })
        sessionId = session.id
        setActive(sessionId)
        setSearchParams({ c: sessionId }, { replace: true })
      }

      const result = await apiRequest('/ai/agent', {
        method: 'POST',
        token,
        body: { message: request, session_id: sessionId },
      })
      if (activeSessionRef.current === sessionId) {
        setConversation((current) => [
          ...current,
          { id: nextMessageId(), role: 'agent', result },
        ])
      }
      refreshSessions()
    } catch (requestError) {
      setConversation((current) =>
        current.map((message) =>
          message.id === userMessage.id ? { ...message, failed: true } : message,
        ),
      )
      setError(requestError.message || 'The Mentora Agent could not complete this request.')
    } finally {
      setBusy(false)
      inputRef.current?.focus()
    }
  }

  const retry = (message) => {
    setConversation((current) => current.filter((item) => item.id !== message.id))
    send(message.text)
  }

  const pickSuggestion = (text, kind) => {
    if (kind === 'question') {
      send(text)
    } else {
      setAgentQuery(text)
      inputRef.current?.focus()
    }
  }

  const visibleSessions = useMemo(() => {
    const filter = historyFilter.trim().toLowerCase()
    const filtered = filter
      ? sessions.filter((session) => session.title.toLowerCase().includes(filter))
      : sessions
    const groups = []
    for (const session of filtered) {
      const label = historyGroup(session.updated_at)
      const last = groups[groups.length - 1]
      if (last && last.label === label) last.items.push(session)
      else groups.push({ label, items: [session] })
    }
    return groups
  }, [sessions, historyFilter])

  const activeTitle =
    sessions.find((session) => session.id === activeSessionId)?.title ||
    (activeSessionId ? 'Conversation' : 'New conversation')

  const historyPanel = (
    <>
      <div className="flex h-14 shrink-0 items-center justify-between gap-2 border-b border-slate-800 px-4">
        <p className="flex items-center gap-2 text-sm font-bold">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-600 text-xs text-white">
            M
          </span>
          Mentora Agent
        </p>
        <button
          type="button"
          onClick={startNewChat}
          className="flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-500 cursor-pointer"
        >
          <span className="text-base leading-none">+</span> New chat
        </button>
      </div>
      {sessions.length > 6 ? (
        <div className="border-b border-slate-800 p-3">
          <input
            type="search"
            value={historyFilter}
            onChange={(event) => setHistoryFilter(event.target.value)}
            placeholder="Search conversations"
            aria-label="Search conversations"
            className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-slate-100 placeholder:text-slate-500 outline-none focus:border-indigo-500"
          />
        </div>
      ) : null}
      <nav aria-label="Conversation history" className="flex-1 overflow-y-auto p-3">
        {sessionsLoading ? (
          <p className="px-2 py-3 text-xs text-slate-500">Loading…</p>
        ) : visibleSessions.length === 0 ? (
          <p className="px-2 py-3 text-xs text-slate-500">
            {historyFilter ? 'No conversations match.' : 'Your conversations will appear here.'}
          </p>
        ) : (
          visibleSessions.map((group) => (
            <div key={group.label} className="mb-4">
              <p className="px-2 pb-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                {group.label}
              </p>
              <ul className="space-y-0.5">
                {group.items.map((session) => {
                  const isActive = activeSessionId === session.id
                  return (
                    <li
                      key={session.id}
                      className={`group flex items-center rounded-lg ${isActive ? 'bg-slate-800' : 'hover:bg-slate-900'}`}
                    >
                      {renamingId === session.id ? (
                        <input
                          autoFocus
                          value={renameValue}
                          maxLength={80}
                          onChange={(event) => setRenameValue(event.target.value)}
                          onBlur={submitRename}
                          onKeyDown={(event) => {
                            if (event.key === 'Enter') submitRename()
                            if (event.key === 'Escape') setRenamingId(null)
                          }}
                          aria-label="Conversation title"
                          className="m-1 min-w-0 flex-1 rounded-md border border-indigo-500 bg-slate-900 px-2 py-1.5 text-sm text-white outline-none"
                        />
                      ) : (
                        <>
                          <button
                            type="button"
                            onClick={() => openSession(session.id)}
                            onDoubleClick={() => beginRename(session)}
                            aria-current={isActive ? 'true' : undefined}
                            className="min-w-0 flex-1 px-3 py-2 text-left cursor-pointer"
                          >
                            <span className="block truncate text-sm">{session.title}</span>
                            <span className="block text-xs text-slate-500">{shortTime(session.updated_at)}</span>
                          </button>
                          <div className={`mr-1.5 shrink-0 gap-0.5 ${isActive ? 'flex' : 'hidden group-hover:flex group-focus-within:flex'}`}>
                            <button
                              type="button"
                              onClick={() => beginRename(session)}
                              className="rounded px-1.5 py-1 text-xs text-slate-400 hover:bg-slate-700 hover:text-white cursor-pointer"
                              aria-label={`Rename ${session.title}`}
                              title="Rename"
                            >
                              ✎
                            </button>
                            <button
                              type="button"
                              onClick={() => deleteSession(session)}
                              className="rounded px-1.5 py-1 text-xs text-slate-400 hover:bg-rose-600 hover:text-white cursor-pointer"
                              aria-label={`Delete ${session.title}`}
                              title="Delete"
                            >
                              ✕
                            </button>
                          </div>
                        </>
                      )}
                    </li>
                  )
                })}
              </ul>
            </div>
          ))
        )}
      </nav>
    </>
  )

  return (
    // A full-screen workspace of its own (rendered outside the app shell).
    <div className="relative flex h-dvh min-h-[24rem] overflow-hidden bg-white">
      <aside className="hidden w-72 shrink-0 flex-col bg-slate-950 text-slate-100 md:flex">
        {historyPanel}
      </aside>

      {historyOpen ? (
        <div className="absolute inset-0 z-30 flex md:hidden">
          <aside className="flex w-72 max-w-[85%] flex-col bg-slate-950 text-slate-100 shadow-xl">
            {historyPanel}
          </aside>
          <button
            type="button"
            aria-label="Close conversations"
            onClick={() => setHistoryOpen(false)}
            className="flex-1 bg-slate-900/40"
          />
        </div>
      ) : null}

      <main className="flex min-w-0 flex-1 flex-col bg-slate-50">
        <header className="flex h-14 shrink-0 items-center gap-3 border-b border-slate-200 bg-white px-4 sm:px-5">
          <button
            type="button"
            onClick={() => setHistoryOpen(true)}
            className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 md:hidden"
          >
            History
          </button>
          <h1 className="min-w-0 flex-1 truncate text-base font-semibold text-slate-900">{activeTitle}</h1>
          <Link
            to={returnTo}
            className="order-last rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            title="Close the agent and return to where you were"
          >
            ✕ Close
          </Link>
          {conversation.length ? (
            <button
              type="button"
              onClick={startNewChat}
              className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-indigo-300 hover:text-indigo-700 cursor-pointer"
            >
              + New chat
            </button>
          ) : null}
        </header>

        <section aria-live="polite" className="flex-1 overflow-y-auto px-4 py-6 sm:px-6">
          {loadingSession ? (
            <p className="text-center text-sm text-slate-500">Opening conversation…</p>
          ) : conversation.length === 0 ? (
            <div className="mx-auto flex min-h-full max-w-3xl flex-col items-center justify-center py-6 text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-600 text-xl font-bold text-white shadow-lg shadow-indigo-200">
                M
              </div>
              <h2 className="mt-4 text-xl font-semibold text-slate-900">How can I help today?</h2>
              <p className="mt-1 max-w-lg text-sm text-slate-500">
                Ask about leads, students, attendance, marks, fees, trials or retention. I answer from
                your institute's live data.
              </p>
              <div className="mt-8 grid w-full gap-3 text-left sm:grid-cols-2">
                {SUGGESTION_GROUPS.map((group) => (
                  <div key={group.title} className="rounded-xl border border-slate-200 bg-white p-3 shadow-sm">
                    <p className="px-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                      {group.title}
                      {group.kind === 'action' ? (
                        <span className="ml-2 font-normal normal-case tracking-normal text-amber-700">
                          makes changes · review before sending
                        </span>
                      ) : null}
                    </p>
                    <ul className="mt-1.5 space-y-0.5">
                      {group.items.map((suggestion) => (
                        <li key={suggestion}>
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => pickSuggestion(suggestion, group.kind)}
                            className="w-full rounded-lg px-2 py-1.5 text-left text-sm text-slate-700 hover:bg-indigo-50 hover:text-indigo-700 disabled:opacity-50 cursor-pointer"
                          >
                            {suggestion}
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="mx-auto max-w-3xl space-y-5">
              {conversation.map((message) =>
                message.role === 'user' ? (
                  <div key={message.id} className="flex flex-col items-end">
                    <div
                      className={`max-w-[80%] whitespace-pre-wrap rounded-2xl rounded-br-md px-4 py-3 text-sm ${
                        message.failed ? 'border border-rose-200 bg-rose-50 text-rose-900' : 'bg-indigo-600 text-white'
                      }`}
                    >
                      {message.text}
                    </div>
                    {message.failed ? (
                      <p className="mt-1 text-xs text-rose-700">
                        Not answered.{' '}
                        <button
                          type="button"
                          onClick={() => retry(message)}
                          disabled={busy}
                          className="font-semibold underline disabled:opacity-50 cursor-pointer"
                        >
                          Retry
                        </button>
                      </p>
                    ) : null}
                  </div>
                ) : (
                  <AgentMessage key={message.id} message={message} />
                ),
              )}
              {busy ? (
                <div className="flex gap-3" aria-label="Mentora is thinking">
                  <div className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-xs font-bold text-white">
                    M
                  </div>
                  <div className="flex items-center gap-1 rounded-2xl rounded-tl-md border border-slate-200 bg-white px-4 py-3.5">
                    {[0, 150, 300].map((delay) => (
                      <span
                        key={delay}
                        className="h-1.5 w-1.5 animate-bounce rounded-full bg-slate-400"
                        style={{ animationDelay: `${delay}ms` }}
                      />
                    ))}
                  </div>
                </div>
              ) : null}
              <div ref={bottomRef} />
            </div>
          )}
        </section>

        {error ? (
          <div role="alert" className="mx-auto mb-2 flex w-full max-w-3xl items-start justify-between gap-3 px-4 sm:px-6">
            <p className="flex-1 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
            <button
              type="button"
              onClick={() => setError('')}
              aria-label="Dismiss error"
              className="mt-1.5 text-xs text-slate-500 hover:text-slate-800 cursor-pointer"
            >
              ✕
            </button>
          </div>
        ) : null}

        <form
          onSubmit={(event) => {
            event.preventDefault()
            send(agentQuery)
          }}
          className="shrink-0 border-t border-slate-200 bg-white px-4 py-3 sm:px-6"
        >
          <div className="mx-auto flex max-w-3xl items-end gap-2 rounded-xl border border-slate-300 bg-white p-1.5 focus-within:border-indigo-500 focus-within:ring-2 focus-within:ring-indigo-100">
            <label htmlFor="agent-query" className="sr-only">Ask the Mentora Agent</label>
            <textarea
              id="agent-query"
              ref={inputRef}
              rows={1}
              value={agentQuery}
              maxLength={2000}
              onChange={(event) => setAgentQuery(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                  event.preventDefault()
                  send(agentQuery)
                }
              }}
              placeholder="Ask Mentora…"
              className="min-w-0 flex-1 resize-none bg-transparent px-2.5 py-2 text-sm outline-none"
            />
            <button
              type="submit"
              disabled={busy || agentQuery.trim().length < MIN_LENGTH}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-40 cursor-pointer"
            >
              {busy ? 'Working…' : 'Send'}
            </button>
          </div>
          <p className="mx-auto mt-1.5 max-w-3xl px-1 text-[11px] text-slate-400">
            Enter to send · Shift + Enter for a new line · Answers can be wrong, so check important
            figures.
          </p>
        </form>
      </main>
    </div>
  )
}
