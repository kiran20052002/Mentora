import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { NotificationCenter } from '../components/NotificationCenter'
import { NotificationsPage } from '../pages/NotificationsPage'

const { mockApiRequest, socketHandlers, mockSocket, mockIo } = vi.hoisted(() => {
  const handlers = {}
  const socket = {
    on: vi.fn((event, callback) => {
      handlers[event] = callback
    }),
    disconnect: vi.fn(),
  }
  return {
    mockApiRequest: vi.fn(),
    socketHandlers: handlers,
    mockSocket: socket,
    mockIo: vi.fn(() => socket),
  }
})

vi.mock('../lib/api', () => ({
  API_BASE_URL: 'http://localhost:8000',
  apiRequest: (...args) => mockApiRequest(...args),
}))

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({ token: 'socket-test-token' }),
}))

vi.mock('socket.io-client', () => ({ io: mockIo }))

const notification = {
  id: 'notice-1',
  organization_id: 'org-1',
  user_id: 'user-1',
  type: 'fee_reminder',
  title: 'Fee reminder sent',
  message: 'A reminder email was sent.',
  link: '/fees',
  is_read: false,
  created_at: '2026-12-09T10:00:00Z',
}

describe('Phase 6 notification center', () => {
  beforeEach(() => {
    mockApiRequest.mockReset()
    mockSocket.disconnect.mockReset()
    mockIo.mockClear()
    Object.keys(socketHandlers).forEach((key) => delete socketHandlers[key])
    mockApiRequest.mockImplementation(async (path) => {
      if (path === '/notifications') return [notification]
      if (path === '/notifications/unread-count') return { unread_count: 1 }
      if (path.endsWith('/read')) return { ...notification, is_read: true }
      return []
    })
  })

  it('shows unread notifications and marks an item as read', async () => {
    render(
      <MemoryRouter>
        <NotificationCenter />
      </MemoryRouter>
    )

    expect(await screen.findByRole('button', { name: /1 unread/ })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /notifications/i }))
    fireEvent.click(await screen.findByText('Fee reminder sent'))

    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith(
        '/notifications/notice-1/read',
        expect.objectContaining({ method: 'PATCH', token: 'socket-test-token' })
      )
    })
    expect(screen.getByRole('button', { name: 'Notifications' })).toBeInTheDocument()
  })

  it('adds authenticated Socket.IO notifications and suppresses duplicate events', async () => {
    render(
      <MemoryRouter>
        <NotificationCenter />
      </MemoryRouter>
    )
    await screen.findByRole('button', { name: /1 unread/ })
    expect(mockIo).toHaveBeenCalledWith(
      'http://localhost:8000',
      expect.objectContaining({ auth: { token: 'socket-test-token' } })
    )
    fireEvent.click(screen.getByRole('button', { name: /notifications/i }))

    const liveNotification = { ...notification, id: 'notice-live', title: 'Live update' }
    act(() => {
      socketHandlers['notification.created'](liveNotification)
      socketHandlers['notification.created'](liveNotification)
    })
    expect(await screen.findByText('Live update')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /2 unread/ })).toBeInTheDocument()
    expect(screen.getAllByText('Live update')).toHaveLength(1)
  })

  it('shows a useful empty state', async () => {
    mockApiRequest.mockImplementation(async (path) => {
      if (path === '/notifications') return []
      if (path === '/notifications/unread-count') return { unread_count: 0 }
      return []
    })
    render(
      <MemoryRouter>
        <NotificationCenter />
      </MemoryRouter>
    )
    fireEvent.click(screen.getByRole('button', { name: 'Notifications' }))
    expect(await screen.findByText('You’re all caught up')).toBeInTheDocument()
  })

  it('renders a dedicated notifications page with unread filtering and mark-all-read', async () => {
    render(
      <MemoryRouter>
        <NotificationsPage />
      </MemoryRouter>
    )

    expect(await screen.findByRole('heading', { name: 'Notifications' })).toBeInTheDocument()
    expect(await screen.findByText('Fee reminder sent')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Unread (1)' }))
    expect(screen.getByText('Fee reminder sent')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Mark all read' }))
    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith(
        '/notifications/notice-1/read',
        expect.objectContaining({ method: 'PATCH', token: 'socket-test-token' }),
      )
    })
  })
})
