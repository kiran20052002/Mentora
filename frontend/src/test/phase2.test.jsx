import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ActivityTimeline } from '../components/ActivityTimeline'
import { ContactsPage } from '../pages/ContactsPage'
import { PipelinePage } from '../pages/PipelinePage'

const mockApiRequest = vi.fn()

vi.mock('../lib/api', () => ({
  apiRequest: (...args) => mockApiRequest(...args),
}))

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({
    token: 'test-jwt-token',
    user: { id: 'u1', name: 'Tutor Owner', role: 'owner' },
    organization: { id: 'org1', name: 'Alpha Coaching' },
    isAuthenticated: true,
    loading: false,
  }),
}))

describe('Phase 2 Frontend Screens', () => {
  beforeEach(() => {
    mockApiRequest.mockReset()
  })

  it('lists, searches, and creates parent contacts', async () => {
    mockApiRequest
      .mockResolvedValueOnce({
        items: [
          {
            id: 'c1',
            parent_name: 'Meera Nair',
            phone: '+91-9876543210',
            email: 'meera@nair.com',
            student_names: ['Rohan Nair', 'Diya Nair'],
            lead_count: 2,
            is_archived: false,
          },
        ],
        total: 1,
        page: 1,
        limit: 10,
        total_pages: 1,
      })
      .mockResolvedValueOnce({
        id: 'c2',
        parent_name: 'Suresh Kulkarni',
        phone: '+91-9811112222',
      })
      .mockResolvedValueOnce({
        items: [],
        total: 0,
        page: 1,
        limit: 10,
        total_pages: 1,
      })

    render(
      <MemoryRouter>
        <ContactsPage />
      </MemoryRouter>
    )

    expect(await screen.findByText('Meera Nair')).toBeInTheDocument()
    expect(screen.getByText('Rohan Nair, Diya Nair')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: '+ Add contact' }))
    fireEvent.change(screen.getByLabelText('Parent name'), {
      target: { value: 'Suresh Kulkarni' },
    })
    fireEvent.change(screen.getByLabelText('Phone'), {
      target: { value: '+91-9811112222' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Save contact' }))

    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith(
        '/contacts',
        expect.objectContaining({
          method: 'POST',
          token: 'test-jwt-token',
        })
      )
    })
  })

  it('renders Kanban pipeline columns and handles stage transition with lost reason', async () => {
    mockApiRequest
      .mockResolvedValueOnce({
        items: [
          {
            id: 'l1',
            student_name: 'Ananya Kulkarni',
            grade: 'Grade 11',
            subject: 'Physics',
            contact_name: 'Suresh Kulkarni',
            stage: 'Inquiry',
            lost_reason: null,
          },
        ],
        total: 1,
        page: 1,
        limit: 100,
        total_pages: 1,
      })
      .mockResolvedValueOnce({
        id: 'l1',
        student_name: 'Ananya Kulkarni',
        grade: 'Grade 11',
        subject: 'Physics',
        contact_name: 'Suresh Kulkarni',
        stage: 'Lost',
        lost_reason: 'Schedule conflict',
      })

    render(
      <MemoryRouter>
        <PipelinePage />
      </MemoryRouter>
    )

    expect(await screen.findByText('Ananya Kulkarni')).toBeInTheDocument()
    expect(screen.getByLabelText('Inquiry column')).toBeInTheDocument()
    expect(screen.getByLabelText('Enrolled column')).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('Move Ananya Kulkarni stage'), {
      target: { value: 'Lost' },
    })

    const reasonInput = await screen.findByPlaceholderText(
      /schedule conflict/i
    )
    fireEvent.change(reasonInput, { target: { value: 'Schedule conflict' } })
    fireEvent.click(screen.getByRole('button', { name: 'Confirm Lost' }))

    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith(
        '/leads/l1/stage',
        expect.objectContaining({
          method: 'PATCH',
          body: { stage: 'Lost', lost_reason: 'Schedule conflict' },
        })
      )
    })
  })

  it('displays chronological activities and logs a new activity', async () => {
    const onAddActivity = vi.fn().mockResolvedValue(undefined)
    render(
      <ActivityTimeline
        loading={false}
        onAddActivity={onAddActivity}
        activities={[
          {
            id: 'a1',
            type: 'stage_change',
            title: 'Lead created in Inquiry stage',
            description: 'Initial inquiry received.',
            created_by_name: 'Tutor Owner',
            created_at: '2026-12-09T10:00:00Z',
          },
        ]}
      />
    )

    expect(screen.getByText('Lead created in Inquiry stage')).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('Type'), { target: { value: 'call' } })
    fireEvent.change(screen.getByLabelText('Summary'), {
      target: { value: 'Follow-up call' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Log activity' }))

    await waitFor(() => {
      expect(onAddActivity).toHaveBeenCalledWith({
        type: 'call',
        title: 'Follow-up call',
        description: null,
      })
    })
  })
})
