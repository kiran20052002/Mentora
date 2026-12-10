import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { io } from 'socket.io-client'
import { useAuth } from '../context/AuthContext'
import { API_BASE_URL, apiRequest } from '../lib/api'

export function NotificationsPage() {
  const { token } = useAuth()
  const navigate = useNavigate()
  const [notifications, setNotifications] = useState([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [filter, setFilter] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadNotifications = useCallback(async () => {
    if (!token) return
    setLoading(true)
    setError('')
    try {
      const [items, unread] = await Promise.all([
        apiRequest('/notifications', { token }),
        apiRequest('/notifications/unread-count', { token }),
      ])
      setNotifications(items)
      setUnreadCount(unread.unread_count)
    } catch (requestError) {
      setError(requestError.message || 'Could not load notifications.')
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => {
    loadNotifications()
  }, [loadNotifications])

  useEffect(() => {
    if (!token) return undefined
    const socket = io(API_BASE_URL, {
      auth: { token },
      transports: ['websocket', 'polling'],
    })
    socket.on('notification.created', (notification) => {
      setNotifications((current) => {
        if (current.some((item) => item.id === notification.id)) return current
        return [notification, ...current]
      })
      if (!notification.is_read) {
        setUnreadCount((count) => count + 1)
      }
    })
    return () => socket.disconnect()
  }, [token])

  const openNotification = async (notification) => {
    if (!notification.is_read) {
      try {
        const updated = await apiRequest(
          `/notifications/${encodeURIComponent(notification.id)}/read`,
          { method: 'PATCH', token },
        )
        setNotifications((current) =>
          current.map((item) => (item.id === updated.id ? updated : item)),
        )
        setUnreadCount((count) => Math.max(0, count - 1))
      } catch (requestError) {
        setError(requestError.message || 'Could not mark notification as read.')
        return
      }
    }
    if (notification.link) navigate(notification.link)
  }

  const markAllRead = async () => {
    const unread = notifications.filter((item) => !item.is_read)
    if (!unread.length) return
    setError('')
    try {
      const updatedItems = await Promise.all(
        unread.map((notification) =>
          apiRequest(
            `/notifications/${encodeURIComponent(notification.id)}/read`,
            { method: 'PATCH', token },
          ),
        ),
      )
      const updatedById = new Map(updatedItems.map((item) => [item.id, item]))
      setNotifications((current) =>
        current.map((item) => updatedById.get(item.id) || item),
      )
      setUnreadCount(0)
    } catch (requestError) {
      setError(requestError.message || 'Could not mark notifications as read.')
    }
  }

  const visibleNotifications =
    filter === 'unread'
      ? notifications.filter((notification) => !notification.is_read)
      : notifications

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Notifications</h1>
          <p className="mt-1 text-sm text-slate-600">
            Updates about reminders, payments, attendance, AI delivery, and system activity.
          </p>
        </div>
        <button
          type="button"
          onClick={markAllRead}
          disabled={unreadCount === 0}
          className="rounded-lg border border-indigo-200 bg-white px-3 py-2 text-sm font-semibold text-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Mark all read
        </button>
      </header>

      {error ? (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      ) : null}

      <div className="flex gap-2">
        {[
          ['all', 'All'],
          ['unread', `Unread${unreadCount ? ` (${unreadCount})` : ''}`],
        ].map(([value, label]) => (
          <button
            key={value}
            type="button"
            onClick={() => setFilter(value)}
            className={`rounded-lg px-3 py-2 text-sm font-medium ${
              filter === value
                ? 'bg-indigo-600 text-white'
                : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        {loading ? (
          <p className="px-5 py-12 text-center text-sm text-slate-500">
            Loading notifications...
          </p>
        ) : visibleNotifications.length === 0 ? (
          <div className="px-5 py-14 text-center">
            <p className="font-semibold text-slate-800">
              {filter === 'unread' ? 'No unread notifications' : 'You’re all caught up'}
            </p>
            <p className="mt-1 text-sm text-slate-500">
              New updates will appear here.
            </p>
            <Link
              to="/dashboard"
              className="mt-4 inline-block text-sm font-semibold text-indigo-700"
            >
              Return to dashboard
            </Link>
          </div>
        ) : (
          <ul className="divide-y divide-slate-100">
            {visibleNotifications.map((notification) => (
              <li key={notification.id}>
                <button
                  type="button"
                  onClick={() => openNotification(notification)}
                  className={`w-full px-5 py-4 text-left transition hover:bg-slate-50 ${
                    notification.is_read ? 'bg-white' : 'bg-indigo-50/60'
                  }`}
                >
                  <div className="flex items-start justify-between gap-4">
                    <div>
                      <p className="font-semibold text-slate-900">{notification.title}</p>
                      <p className="mt-1 text-sm leading-6 text-slate-600">
                        {notification.message}
                      </p>
                    </div>
                    {!notification.is_read ? (
                      <span
                        aria-label="Unread"
                        className="mt-2 h-2.5 w-2.5 shrink-0 rounded-full bg-indigo-600"
                      />
                    ) : null}
                  </div>
                  <time className="mt-2 block text-xs text-slate-400">
                    {new Date(notification.created_at).toLocaleString()}
                  </time>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
