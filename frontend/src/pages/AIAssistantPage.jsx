import { useEffect, useRef, useState } from 'react'
import { AIFormattedText } from '../components/AIFormattedText'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../lib/api'

const suggestedRequests = [
  'Which leads need follow-up this week?',
  'Which students have attendance below 75%?',
  'Show the students with outstanding fees.',
  'Which students may need retention attention?',
  'Summarize the current trial pipeline.',
  'Process due reminders.',
  'Generate low-attendance alerts.',
  'Generate the weekly institute summary.',
]

export function AIAssistantPage() {
  const { token } = useAuth()
  const [agentQuery, setAgentQuery] = useState('')
  const [conversation, setConversation] = useState([])
  const [sessions, setSessions] = useState([])
  const [activeSessionId, setActiveSessionId] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const bottomRef = useRef(null)

  const loadSession = async (sessionId) => {
    const detail = await apiRequest(`/ai/sessions/${encodeURIComponent(sessionId)}`, { token })
    setActiveSessionId(sessionId)
    setConversation(
      detail.messages.map((message) =>
        message.role === 'agent'
          ? { role: 'agent', result: { answer: message.text } }
          : { role: 'user', text: message.text },
      ),
    )
  }

  useEffect(() => {
    let active = true
    apiRequest('/ai/sessions', { token })
      .then((sessionData) => {
        if (!active) return
        setSessions(sessionData)
        if (sessionData.length) {
          loadSession(sessionData[0].id).catch((requestError) => {
            if (active) setError(requestError.message || 'Failed to load the conversation.')
          })
        }
      })
      .catch((requestError) => {
        if (active) setError(requestError.message || 'Failed to load the agent.')
      })
    return () => {
      active = false
    }
  }, [token])

  useEffect(() => {
    if (typeof bottomRef.current?.scrollIntoView === 'function') {
      bottomRef.current.scrollIntoView({ behavior: 'smooth' })
    }
  }, [conversation, busy])

  const startNewChat = async () => {
    setError('')
    try {
      const session = await apiRequest('/ai/sessions', {
        method: 'POST',
        token,
      })
      setSessions((current) => [session, ...current])
      setActiveSessionId(session.id)
      setConversation([])
      setAgentQuery('')
    } catch (requestError) {
      setError(requestError.message || 'Failed to start a new conversation.')
    }
  }

  const deleteSession = async (sessionId) => {
    try {
      await apiRequest(`/ai/sessions/${encodeURIComponent(sessionId)}`, {
        method: 'DELETE',
        token,
      })
      setSessions((current) => current.filter((session) => session.id !== sessionId))
      if (activeSessionId === sessionId) {
        setActiveSessionId(null)
        setConversation([])
      }
    } catch (requestError) {
      setError(requestError.message || 'Failed to delete the conversation.')
    }
  }

  const runAgent = async (event) => {
    event?.preventDefault()
    const request = agentQuery.trim()
    if (request.length < 3) return

    setBusy(true)
    setError('')
    setConversation((current) => [...current, { role: 'user', text: request }])
    setAgentQuery('')

    try {
      let sessionId = activeSessionId
      if (!sessionId) {
        const session = await apiRequest('/ai/sessions', {
          method: 'POST',
          token,
        })
        sessionId = session.id
        setSessions((current) => [session, ...current])
        setActiveSessionId(sessionId)
      }

      const result = await apiRequest('/ai/agent', {
        method: 'POST',
        token,
        body: { message: request, session_id: sessionId },
      })
      setConversation((current) => [...current, { role: 'agent', result }])
      setSessions(await apiRequest('/ai/sessions', { token }))
    } catch (requestError) {
      setError(requestError.message || 'The Mentora Agent could not complete this request.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="-m-4 flex min-h-[calc(100vh-4rem)] overflow-hidden rounded-2xl border border-slate-200 bg-white sm:-m-6">
      <aside className="hidden w-72 shrink-0 flex-col border-r border-slate-800 bg-slate-950 text-slate-100 md:flex">
        <div className="flex h-16 items-center justify-between border-b border-slate-800 px-4">
          <p className="text-sm font-bold">History</p>
          <button
            type="button"
            onClick={startNewChat}
            className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-xl text-white hover:bg-indigo-500"
            aria-label="Start new chat"
          >
            +
          </button>
        </div>
        <div className="flex-1 space-y-1 overflow-y-auto p-3">
          {sessions.length === 0 ? (
            <p className="px-2 py-3 text-xs font-medium uppercase tracking-wide text-slate-500">
              No recent sessions
            </p>
          ) : (
            sessions.map((session) => (
              <div
                key={session.id}
                className={`group flex items-center rounded-lg ${activeSessionId === session.id ? 'bg-slate-800' : 'hover:bg-slate-900'}`}
              >
                <button
                  type="button"
                  onClick={() => loadSession(session.id).catch((requestError) => setError(requestError.message))}
                  className="min-w-0 flex-1 px-3 py-2 text-left"
                >
                  <span className="block truncate text-sm">{session.title}</span>
                  <span className="block text-xs text-slate-500">
                    {new Date(session.updated_at).toLocaleDateString()}
                  </span>
                </button>
                <button
                  type="button"
                  onClick={() => deleteSession(session.id)}
                  className="mr-2 hidden rounded px-2 py-1 text-xs text-slate-400 hover:text-white group-hover:block"
                  aria-label={`Delete ${session.title}`}
                >
                  Delete
                </button>
              </div>
            ))
          )}
        </div>
      </aside>

      <main className="flex min-w-0 flex-1 flex-col bg-slate-50">
        <header className="flex h-16 items-center justify-between border-b border-slate-200 bg-white px-5">
          <div>
            <h1 className="text-lg font-bold text-slate-900">Mentora Agent</h1>
          </div>
        </header>

        {error ? (
          <div role="alert" className="mx-5 mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        ) : null}

        <section aria-live="polite" className="flex-1 overflow-y-auto px-5 py-6">
          {conversation.length === 0 ? (
            <div className="mx-auto flex min-h-[55vh] max-w-3xl flex-col items-center justify-center text-center">
              <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-600 text-xl text-white shadow-lg shadow-indigo-200">
                M
              </div>
              <p className="mt-2 text-sm text-slate-500">
                Ask about leads, students, attendance, academics, fees, trials, retention, and email context.
              </p>
              <div className="mt-8 flex flex-wrap justify-center gap-2">
                {suggestedRequests.map((suggestion) => (
                  <button
                    key={suggestion}
                    type="button"
                    onClick={() => setAgentQuery(suggestion)}
                    className="rounded-full border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 shadow-sm hover:border-indigo-300 hover:text-indigo-700"
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="mx-auto max-w-3xl space-y-4">
              {conversation.map((message, index) =>
                message.role === 'user' ? (
                  <div key={index} className="flex justify-end">
                    <div className="max-w-[80%] rounded-2xl rounded-br-md bg-indigo-600 px-4 py-3 text-sm text-white">
                      {message.text}
                    </div>
                  </div>
                ) : (
                  <div key={index} className="max-w-[90%] rounded-2xl rounded-bl-md border border-slate-200 bg-white px-4 py-3">
                    <AIFormattedText text={message.result.answer} />
                  </div>
                ),
              )}
              {busy ? (
                <div className="max-w-[90%] rounded-2xl rounded-bl-md border border-slate-200 bg-white px-4 py-3 text-sm text-slate-500">
                  Thinking...
                </div>
              ) : null}
              <div ref={bottomRef} />
            </div>
          )}
        </section>

        <form onSubmit={runAgent} className="border-t border-slate-200 bg-white p-4">
          <div className="mx-auto flex max-w-3xl gap-2">
            <label htmlFor="agent-query" className="sr-only">Ask the Mentora Agent</label>
            <input
              id="agent-query"
              value={agentQuery}
              onChange={(event) => setAgentQuery(event.target.value)}
              placeholder="Ask Mentora..."
              className="min-w-0 flex-1 rounded-lg border border-slate-300 px-4 py-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
            />
            <button
              type="submit"
              disabled={busy || agentQuery.trim().length < 3}
              className="rounded-lg bg-indigo-600 px-5 py-3 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50"
            >
              Send
            </button>
          </div>
        </form>
      </main>
    </div>
  )
}
