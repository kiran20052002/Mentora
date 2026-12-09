import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { DashboardPage } from '../pages/DashboardPage'
import { ReportsPage } from '../pages/ReportsPage'

const mockApiRequest = vi.fn()
const mockDownloadCsv = vi.fn()

vi.mock('../lib/api', () => ({
  apiRequest: (...args) => mockApiRequest(...args),
  downloadAnalyticsCsv: (...args) => mockDownloadCsv(...args),
}))

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({
    token: 'analytics-token',
    user: { name: 'Aarav', role: 'owner' },
    organization: {
      id: 'org-1',
      name: 'North Academy',
      settings: { currency: 'INR' },
    },
  }),
}))

const dashboardData = {
  active_students: 12,
  new_inquiries: 8,
  enrolled_leads: 2,
  admission_conversion_rate: 25,
  admission_conversion_numerator: 2,
  admission_conversion_denominator: 8,
  upcoming_trial_count: 1,
  upcoming_trials: [{
    id: 'trial-1',
    student_name: 'Mira Rao',
    scheduled_date: '2026-12-10',
    scheduled_time: '10:00',
    subject: 'Mathematics',
    batch: 'Morning Math',
    assigned_tutor: 'Tutor One',
  }],
  outstanding_fees: 2500,
  collected_revenue: 1250,
  attendance: {
    sessions: 4,
    marked_entries: 30,
    present_count: 25,
    late_count: 2,
    absent_count: 3,
    attendance_percentage: 90,
  },
  recent_activities: [{
    id: 'activity-1',
    title: 'Trial scheduled: Algebra',
    type: 'trial_event',
    description: 'A session was scheduled.',
    created_by_name: 'Aarav',
    created_at: '2026-12-09T08:00:00Z',
  }],
}

const reportData = {
  report_type: 'fees',
  description: 'Collections filtered by the selected dimensions.',
  metrics: { collected_revenue: 250, outstanding_fees: 500, payment_records: 2 },
  columns: ['payment_date', 'method', 'net_amount'],
  rows: [{ payment_date: '2026-12-09', method: 'UPI', net_amount: 250 }],
  chart_rows: [{ label: 'UPI', value: 250 }],
}

describe('Phase 7 dashboard and reports', () => {
  beforeEach(() => {
    mockApiRequest.mockReset()
    mockDownloadCsv.mockReset()
  })

  it('renders backend dashboard metrics and applies an inclusive date range', async () => {
    mockApiRequest.mockImplementation(async (path) => {
      if (path.startsWith('/analytics/dashboard')) return dashboardData
      return []
    })

    render(<MemoryRouter><DashboardPage /></MemoryRouter>)
    expect(await screen.findByText('12')).toBeInTheDocument()
    expect(screen.getByText('25.00%')).toBeInTheDocument()
    expect(screen.getByText('INR 1250.00')).toBeInTheDocument()
    expect(screen.getByText('90.00%')).toBeInTheDocument()
    expect(screen.getByText('Mira Rao')).toBeInTheDocument()
    expect(screen.getByText('Trial scheduled: Algebra')).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('From'), { target: { value: '2026-12-01' } })
    fireEvent.change(screen.getByLabelText('To'), { target: { value: '2026-12-09' } })
    fireEvent.click(screen.getByRole('button', { name: 'Apply date range' }))

    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenLastCalledWith(
        '/analytics/dashboard?from_date=2026-12-01&to_date=2026-12-09',
        { token: 'analytics-token' }
      )
    })
  })

  it('filters reports and exports the same organization-scoped result as CSV', async () => {
    mockApiRequest.mockImplementation(async (path) => {
      if (path === '/batches') {
        return [{ id: 'batch-1', name: 'Morning Math', subject: 'Mathematics' }]
      }
      if (path.startsWith('/analytics/reports/')) {
        return { ...reportData, report_type: path.includes('/fees') ? 'fees' : 'lead_sources' }
      }
      return []
    })

    render(<MemoryRouter><ReportsPage /></MemoryRouter>)
    expect(await screen.findByText('Filtered report data')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Report'), { target: { value: 'fees' } })
    fireEvent.change(screen.getByLabelText('From date'), { target: { value: '2026-12-01' } })
    fireEvent.change(screen.getByLabelText('To date'), { target: { value: '2026-12-09' } })
    fireEvent.change(screen.getByLabelText('Batch'), { target: { value: 'batch-1' } })
    fireEvent.change(screen.getByLabelText('Subject'), { target: { value: 'Mathematics' } })
    fireEvent.change(screen.getByLabelText('Lead source'), { target: { value: 'referral' } })
    fireEvent.click(screen.getByRole('button', { name: 'Apply filters' }))

    const filteredPath =
      '/analytics/reports/fees?from_date=2026-12-01&to_date=2026-12-09&batch_id=batch-1&subject=Mathematics&lead_source=referral'
    await waitFor(() => expect(mockApiRequest).toHaveBeenCalledWith(filteredPath, { token: 'analytics-token' }))
    fireEvent.click(screen.getByRole('button', { name: 'Export CSV' }))
    await waitFor(() => {
      expect(mockDownloadCsv).toHaveBeenCalledWith(
        filteredPath.replace('/analytics/reports/fees?', '/analytics/reports/fees/csv?'),
        'analytics-token'
      )
    })
  })
})
