import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { LeadDetailPage } from '../pages/LeadDetailPage'
import { StudentsPage } from '../pages/StudentsPage'
import { TrialsPage } from '../pages/TrialsPage'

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

describe('Phase 3 Frontend Screens', () => {
  beforeEach(() => {
    mockApiRequest.mockReset()
  })

  it('schedules a trial, switches to calendar view, and records an outcome', async () => {
    mockApiRequest.mockImplementation(async (path, options = {}) => {
      if (path.startsWith('/trials') && !options.method) {
        return [
          {
            id: 't1',
            lead_id: 'l1',
            student_name: 'Aarav Mehta',
            scheduled_date: '2026-12-20',
            scheduled_time: '17:00',
            subject: 'Mathematics',
            batch: 'Evening 5PM',
            assigned_tutor: 'Ms. Kapoor',
            status: 'Scheduled',
            outcome: null,
          },
        ]
      }
      if (path.startsWith('/leads?')) {
        return {
          items: [
            {
              id: 'l1',
              student_name: 'Aarav Mehta',
              subject: 'Mathematics',
            },
          ],
        }
      }
      if (path === '/trials/t1/outcome' && options.method === 'POST') {
        return {
          id: 't1',
          lead_id: 'l1',
          student_name: 'Aarav Mehta',
          scheduled_date: '2026-12-20',
          scheduled_time: '17:00',
          subject: 'Mathematics',
          batch: 'Evening 5PM',
          assigned_tutor: 'Ms. Kapoor',
          status: 'Completed',
          outcome: 'interested',
        }
      }
      return {}
    })

    render(
      <MemoryRouter>
        <TrialsPage />
      </MemoryRouter>
    )

    expect(await screen.findByText('Aarav Mehta')).toBeInTheDocument()

    // Switch to calendar view
    fireEvent.click(screen.getByRole('button', { name: 'Calendar View' }))
    expect(screen.getByText('2026-12-20')).toBeInTheDocument()

    // Switch back to list view and record outcome
    fireEvent.click(screen.getByRole('button', { name: 'List View' }))
    fireEvent.click(screen.getByRole('button', { name: 'Record outcome' }))
    fireEvent.click(screen.getByRole('button', { name: 'Save outcome' }))

    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith(
        '/trials/t1/outcome',
        expect.objectContaining({
          method: 'POST',
          body: expect.objectContaining({
            status: 'Completed',
            attendance: true,
            outcome: 'interested',
          }),
        })
      )
    })
  })

  it('displays conflict error when scheduling a conflicting trial', async () => {
    mockApiRequest.mockImplementation(async (path, options = {}) => {
      if (path === '/trials' && !options.method) return []
      if (path.startsWith('/leads?')) {
        return {
          items: [{ id: 'l1', student_name: 'Aarav Mehta', subject: 'Math' }],
        }
      }
      if (path === '/trials' && options.method === 'POST') {
        throw new Error("Tutor 'Ms. Kapoor' already has a trial scheduled.")
      }
      return {}
    })

    render(
      <MemoryRouter>
        <TrialsPage />
      </MemoryRouter>
    )

    await screen.findByText(/No trial classes scheduled yet/i)
    fireEvent.click(screen.getByRole('button', { name: '+ Schedule trial' }))

    fireEvent.change(screen.getByLabelText('Date'), {
      target: { value: '2026-12-20' },
    })
    fireEvent.change(screen.getByLabelText('Subject'), {
      target: { value: 'Math' },
    })
    fireEvent.change(screen.getByLabelText('Batch'), {
      target: { value: 'Evening 5PM' },
    })
    fireEvent.change(screen.getByLabelText('Assigned tutor'), {
      target: { value: 'Ms. Kapoor' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Confirm schedule' }))

    expect(
      await screen.findByText(/already has a trial scheduled/i)
    ).toBeInTheDocument()
  })

  it('converts a lead to an Active student from LeadDetailPage and lists students', async () => {
    mockApiRequest.mockImplementation(async (path, options = {}) => {
      if (path === '/leads/l1' && !options.method) {
        return {
          id: 'l1',
          contact_id: 'c1',
          contact_name: 'Rajesh Mehta',
          student_name: 'Aarav Mehta',
          grade: 'Grade 10',
          subject: 'Mathematics',
          source: 'website',
          preferred_batch: 'Evening 5PM',
          stage: 'Trial',
          notes: null,
        }
      }
      if (path === '/leads/l1/activities') return []
      if (path === '/ai/leads/l1/score') {
        const notFound = new Error('No score')
        notFound.status = 404
        throw notFound
      }
      if (path === '/ai/drafts?lead_id=l1') return []
      if (path === '/leads/l1/convert' && options.method === 'POST') {
        return {
          id: 's1',
          student_name: 'Aarav Mehta',
          lifecycle_status: 'Active',
        }
      }
      return {}
    })

    render(
      <MemoryRouter initialEntries={['/leads/l1']}>
        <Routes>
          <Route path="/leads/:leadId" element={<LeadDetailPage />} />
        </Routes>
      </MemoryRouter>
    )

    const convertBtn = await screen.findByRole('button', {
      name: 'Convert to Active Student',
    })
    fireEvent.click(convertBtn)

    expect(
      await screen.findByText(/Enrolled as Active student \(Aarav Mehta\)/i)
    ).toBeInTheDocument()

    // Verify StudentsPage renders enrolled student
    mockApiRequest.mockResolvedValueOnce([
      {
        id: 's1',
        lead_id: 'l1',
        contact_id: 'c1',
        contact_name: 'Rajesh Mehta',
        student_name: 'Aarav Mehta',
        grade: 'Grade 10',
        subject: 'Mathematics',
        batch: 'Evening 5PM',
        lifecycle_status: 'Active',
      },
    ])

    render(
      <MemoryRouter>
        <StudentsPage />
      </MemoryRouter>
    )

    expect(await screen.findByText('Active')).toBeInTheDocument()
  })
})
