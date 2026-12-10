import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { io } from 'socket.io-client'
import { useAuth } from '../context/AuthContext'
import { API_BASE_URL, apiRequest } from '../lib/api'

export function NotificationCenter() {
  const { token } = useAuth()
  const navigate = useNavigate()
  const [notifications, setNotifications] = useState([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const seenIds = useRef(new Set())
  const notificationsRef = useRef([])

  const loadNotifications = useCallback(async () => {
    if (!token) return
    try {
      const [items, unread] = await Promise.all([
        apiRequest('/notifications', { token }),
        apiRequest('/notifications/unread-count', { token }),
      ])
      const responseIds = new Set(items.map((item) => item.id))
      const liveItems = notificationsRef.current.filter(
        (item) => !responseIds.has(item.id)
      )
      const merged = [...items, ...liveItems]
      notificationsRef.current = merged
      seenIds.current = new Set(merged.map((item) => item.id))
      setNotifications(merged)
      setUnreadCount(
        unread.unread_count + liveItems.filter((item) => !item.is_read).length
      )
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
      if (seenIds.current.has(notification.id)) return
      seenIds.current.add(notification.id)
      const next = [notification, ...notificationsRef.current]
      notificationsRef.current = next
      setNotifications(next)
      if (!notification.is_read) {
        setUnreadCount((count) => count + 1)
      }
    })
    socket.on('dashboard.updated', () => {
      window.dispatchEvent(new CustomEvent('mentora:dashboard-updated'))
    })
    return () => socket.disconnect()
  }, [token])

  const markRead = async (notification) => {
    if (!notification.is_read) {
      try {
        const updated = await apiRequest(
          `/notifications/${encodeURIComponent(notification.id)}/read`,
          { method: 'PATCH', token }
        )
        const next = notificationsRef.current.map((item) =>
          item.id === updated.id ? updated : item
        )
        notificationsRef.current = next
        setNotifications(next)
        setUnreadCount((count) => Math.max(0, count - 1))
      } catch (requestError) {
        setError(requestError.message || 'Could not mark notification as read.')
        return
      }
    }
    if (notification.link) {
      navigate(notification.link)
      setOpen(false)
    }
  }

  return (
    <div className="relative">
      <button
        type="button"
        aria-label={`Notifications${unreadCount ? `, ${unreadCount} unread` : ''}`}
        aria-expanded={open}
        onClick={() => {
          setOpen((value) => !value)
          if (!open) {
            setLoading(true)
            loadNotifications()
          }
        }}
        className="relative rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
      >
        Notifications
        {unreadCount > 0 && (
          <span className="ml-2 inline-flex min-w-5 items-center justify-center rounded-full bg-indigo-600 px-1.5 py-0.5 text-xs font-semibold text-white">
            {unreadCount > 99 ? '99+' : unreadCount}
          </span>
        )}
      </button>
      {open && (
        <section
          aria-label="Notification center"
          className="absolute right-0 z-30 mt-2 w-[min(22rem,calc(100vw-2rem))] overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl"
        >
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="font-semibold text-slate-900">Notifications</h2>
            <button
              type="button"
              onClick={loadNotifications}
              className="text-xs font-medium text-indigo-700 hover:text-indigo-900"
            >
              Refresh
            </button>
          </div>
          {error && (
            <p role="alert" className="px-4 py-3 text-sm text-rose-700">
              {error}
            </p>
          )}
          {loading ? (
            <p className="px-4 py-8 text-center text-sm text-slate-500">
              Loading notifications…
            </p>
          ) : notifications.length === 0 ? (
            <div className="px-4 py-10 text-center">
              <p className="text-sm font-medium text-slate-700">You’re all caught up</p>
              <p className="mt-1 text-xs text-slate-500">New updates will appear here.</p>
            </div>
          ) : (
            <ul className="max-h-[min(65vh,28rem)] overflow-y-auto divide-y divide-slate-100">
              {notifications.map((notification) => (
                <li key={notification.id}>
                  <button
                    type="button"
                    onClick={() => markRead(notification)}
                    className={`w-full px-4 py-3 text-left hover:bg-slate-50 ${
                      notification.is_read ? 'bg-white' : 'bg-indigo-50/60'
                    }`}
                  >
                    <span className="flex items-start justify-between gap-3">
                      <span className="text-sm font-semibold text-slate-900">
                        {notification.title}
                      </span>
                      {!notification.is_read && (
                        <span
                          aria-label="Unread"
                          className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-indigo-600"
                        />
                      )}
                    </span>
                    <span className="mt-1 block text-sm text-slate-600">
                      {notification.message}
                    </span>
                    <time className="mt-2 block text-xs text-slate-400">
                      {new Date(notification.created_at).toLocaleString()}
                    </time>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  )
}
