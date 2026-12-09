import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AIAssistantPage } from '../pages/AIAssistantPage'

const mockApiRequest = vi.fn()

vi.mock('../lib/api', () => ({
  apiRequest: (...args) => mockApiRequest(...args),
}))

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({ token: 'phase8-token' }),
}))

const student = {
  id: 'student-1',
  student_name: 'Mira Rao',
}

const fee = {
  id: 'fee-1',
  title: 'Term tuition',
  amount: 500,
  total_paid: 100,
  outstanding_amount: 400,
  status: 'partial',
}

const draft = {
  id: 'draft-1',
  kind: 'fee_reminder',
  status: 'draft',
  recipient_email: 'parent@example.com',
  subject: 'Fee reminder',
  body: 'A reminder draft.',
}

describe('Phase 8 AI assistant workflows', () => {
  beforeEach(() => {
    mockApiRequest.mockReset()
    mockApiRequest.mockImplementation(async (path, options = {}) => {
      if (path === '/students') return [student]
      if (path === '/ai/usage') {
        return { month: '2026-12', requests_used: 2, requests_limit: 100 }
      }
      if (path === '/ai/retention/insights') return []
      if (path.startsWith('/ai/drafts?student_id=')) return []
      if (path.startsWith('/fees?student_id=')) return [fee]
      if (path === '/ai/copilot') {
        return {
          answer: 'Mira has one partial fee.',
          filters: { get_student_fees: { student_id: student.id } },
          supporting_records: [{
            tool: 'get_student_fees',
            fee_id: fee.id,
            title: fee.title,
            outstanding_amount: fee.outstanding_amount,
          }],
        }
      }
      if (path.endsWith('/fees/answer')) {
        return {
          answer: 'The current outstanding balance is 400.',
          supporting_records: [{ ...fee, fee_id: fee.id }],
        }
      }
      if (path.endsWith('/reminder-draft')) return draft
      if (path === `/ai/drafts/${draft.id}` && options.method === 'PATCH') {
        return { ...draft, subject: options.body.subject, body: options.body.body }
      }
      if (path.endsWith('/approve')) {
        return {
          ...draft,
          subject: 'Edited reminder',
          status: 'approved',
          approved_by: 'user-1',
        }
      }
      if (path.endsWith('/send')) {
        return {
          ...draft,
          subject: 'Edited reminder',
          status: 'sent',
          delivered_at: '2026-12-09T12:00:00Z',
        }
      }
      throw new Error(`Unexpected API request: ${path}`)
    })
  })

  it('shows scoped copilot evidence and a fee answer, then reviews and approves before sending', async () => {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(true)
    render(<AIAssistantPage />)

    await screen.findByRole('option', { name: 'Mira Rao' })
    fireEvent.change(screen.getByLabelText('Ask Mentora'), {
      target: { value: 'What fees are outstanding for Mira?' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Ask Copilot' }))
    expect(await screen.findByText('Mira has one partial fee.')).toBeInTheDocument()
    expect(screen.getByText('get_student_fees')).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('Ask about fees'), {
      target: { value: 'What is currently outstanding?' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Ask about fees' }))
    expect(await screen.findByText('The current outstanding balance is 400.')).toBeInTheDocument()
    expect(screen.getByText(/Term tuition: partial; paid 100; outstanding 400/)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Draft reminder' }))
    expect(await screen.findByText('Review email draft')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Subject'), {
      target: { value: 'Edited reminder' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Save edits' }))
    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith(
        `/ai/drafts/${draft.id}`,
        expect.objectContaining({ method: 'PATCH' })
      )
    })
    fireEvent.click(screen.getByRole('button', { name: 'Approve email' }))
    expect(await screen.findByText('approved')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Send approved email' }))

    await waitFor(() => {
      expect(confirm).toHaveBeenCalledWith(
        'Send the approved email to parent@example.com?'
      )
      expect(mockApiRequest).toHaveBeenCalledWith(
        `/ai/drafts/${draft.id}/send`,
        expect.objectContaining({ method: 'POST' })
      )
      expect(screen.getByText('sent')).toBeInTheDocument()
    })
    confirm.mockRestore()
  })
})
