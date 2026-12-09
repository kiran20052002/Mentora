import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { DashboardPage } from '../pages/DashboardPage'
import { FeesPage } from '../pages/FeesPage'

const mockApiRequest = vi.fn()
const mockDownloadReceipt = vi.fn()

vi.mock('../lib/api', () => ({
  apiRequest: (...args) => mockApiRequest(...args),
  downloadPaymentReceipt: (...args) => mockDownloadReceipt(...args),
}))

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({
    token: 'test-token',
    user: { name: 'Aarav' },
    organization: { name: 'North Academy', settings: { currency: 'INR' } },
  }),
}))

describe('Phase 5 fees and external payments', () => {
  beforeEach(() => {
    mockApiRequest.mockReset()
    mockDownloadReceipt.mockReset()
  })

  it('creates an installment fee, records a partial payment and downloads its receipt', async () => {
    let fees = []
    let payments = []
    const fee = {
      id: 'f1',
      student_id: 's1',
      student_name: 'Aarav Mehta',
      title: 'Term tuition',
      fee_type: 'installments',
      amount: 100,
      total_paid: 0,
      outstanding_amount: 100,
      status: 'unpaid',
      installments: [
        { id: 'i1', due_date: '2026-12-10', amount: 60, paid_amount: 0, outstanding_amount: 60, status: 'unpaid' },
        { id: 'i2', due_date: '2027-01-10', amount: 40, paid_amount: 0, outstanding_amount: 40, status: 'unpaid' },
      ],
    }
    const payment = {
      id: 'p1',
      fee_id: 'f1',
      student_id: 's1',
      student_name: 'Aarav Mehta',
      fee_title: 'Term tuition',
      amount: 30,
      method: 'UPI',
      payment_date: '2026-12-01',
      receipt_number: 'MTR-ORG-2026-1234567890',
      record_type: 'payment',
      status: 'confirmed',
    }
    mockApiRequest.mockImplementation(async (path, options = {}) => {
      if (path === '/students') return [{ id: 's1', student_name: 'Aarav Mehta' }]
      if (path === '/fees' && options.method === 'POST') {
        expect(options.body).toMatchObject({
          student_id: 's1',
          fee_type: 'installments',
          amount: 100,
          installments: [
            { due_date: '2026-12-10', amount: 60 },
            { due_date: '2027-01-10', amount: 40 },
          ],
        })
        fees = [fee]
        return fee
      }
      if (path === '/fees/f1/payments') {
        expect(options.body).toMatchObject({
          amount: 30,
          method: 'UPI',
          installment_id: 'i1',
        })
        payments = [payment]
        return payment
      }
      if (path === '/payments/p1/reverse') {
        const reversal = {
          ...payment,
          id: 'p2',
          receipt_number: 'MTR-ORG-2026-REVERSAL',
          record_type: 'reversal',
          status: 'reversed',
        }
        payments = [{ ...payment, status: 'reversed', reversed_by: 'p2' }, reversal]
        return reversal
      }
      if (path.startsWith('/fees')) return fees
      if (path.startsWith('/payments')) return payments
      return []
    })

    render(<MemoryRouter><FeesPage /></MemoryRouter>)
    fireEvent.change(await screen.findByLabelText('Student'), { target: { value: 's1' } })
    fireEvent.change(screen.getByLabelText('Fee title'), { target: { value: 'Term tuition' } })
    fireEvent.change(screen.getByLabelText('Fee type'), { target: { value: 'installments' } })
    fireEvent.change(screen.getByLabelText('Total amount'), { target: { value: '100' } })
    fireEvent.change(screen.getAllByLabelText('Due date')[0], { target: { value: '2026-12-10' } })
    fireEvent.change(screen.getAllByLabelText('Installment amount')[0], { target: { value: '60' } })
    fireEvent.click(screen.getByRole('button', { name: 'Add installment' }))
    fireEvent.change(screen.getAllByLabelText('Due date')[1], { target: { value: '2027-01-10' } })
    fireEvent.change(screen.getAllByLabelText('Installment amount')[1], { target: { value: '40' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create fee' }))

    expect(await screen.findByText('Term tuition')).toBeInTheDocument()
    fireEvent.change(await screen.findByLabelText('Amount received'), { target: { value: '30' } })
    fireEvent.change(screen.getByLabelText('Installment'), { target: { value: 'i1' } })
    fireEvent.change(screen.getAllByLabelText('Method')[0], { target: { value: 'UPI' } })
    fireEvent.click(screen.getByRole('button', { name: 'Record payment' }))

    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith(
        '/fees/f1/payments',
        expect.objectContaining({ method: 'POST' })
      )
    })
    expect(await screen.findByText('MTR-ORG-2026-1234567890')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Download receipt' }))
    expect(mockDownloadReceipt).toHaveBeenCalledWith('p1', 'test-token')
    fireEvent.change(screen.getByLabelText('Reversal reason for MTR-ORG-2026-1234567890'), {
      target: { value: 'Recorded against the wrong fee' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Reverse' }))
    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith(
        '/payments/p1/reverse',
        expect.objectContaining({
          method: 'POST',
          body: { reason: 'Recorded against the wrong fee' },
        })
      )
    })
    fireEvent.change(screen.getAllByLabelText('Method')[1], { target: { value: 'UPI' } })
    await waitFor(() => expect(mockApiRequest).toHaveBeenCalledWith('/payments?method=UPI', expect.anything()))
  })

  it('shows backend-calculated collected revenue and outstanding fees on the dashboard', async () => {
    mockApiRequest.mockResolvedValue({
      from_date: '2026-12-01',
      to_date: '2026-12-09',
      active_students: 2,
      new_inquiries: 3,
      enrolled_leads: 1,
      admission_conversion_rate: 33.33,
      admission_conversion_numerator: 1,
      admission_conversion_denominator: 3,
      upcoming_trials: [],
      upcoming_trial_count: 0,
      collected_revenue: 125.5,
      outstanding_fees: 54,
      attendance: {
        sessions: 0,
        marked_entries: 0,
        present_count: 0,
        late_count: 0,
        absent_count: 0,
        attendance_percentage: 0,
      },
      recent_activities: [],
    })

    render(<MemoryRouter><DashboardPage /></MemoryRouter>)

    expect(await screen.findByText('INR 125.50')).toBeInTheDocument()
    expect(screen.getByText('INR 54.00')).toBeInTheDocument()
  })
})
