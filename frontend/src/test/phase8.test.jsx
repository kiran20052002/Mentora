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

describe('Phase 8 centralized Mentora Agent', () => {
  beforeEach(() => {
    mockApiRequest.mockReset()
    mockApiRequest.mockImplementation(async (path, options = {}) => {
      if (path === '/ai/sessions') {
        if (options.method === 'POST') {
          return {
            id: 'session-1',
            organization_id: 'org-1',
            user_id: 'user-1',
            title: 'New conversation',
            created_at: '2026-12-10T09:00:00Z',
            updated_at: '2026-12-10T09:00:00Z',
          }
        }
        return []
      }
      if (path === '/ai/agent') {
        return {
          answer: 'Mira Rao is below the attendance threshold.',
        }
      }
      throw new Error(`Unexpected API request: ${path}`)
    })
  })

  it('runs the agent and displays only the response', async () => {
    render(<AIAssistantPage />)

    fireEvent.change(screen.getByLabelText('Ask the Mentora Agent'), {
      target: { value: 'Which students have attendance below 75%?' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Send' }))

    expect(await screen.findByText('Mira Rao is below the attendance threshold.')).toBeInTheDocument()
    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith(
        '/ai/agent',
        expect.objectContaining({
          method: 'POST',
          body: {
            message: 'Which students have attendance below 75%?',
            session_id: 'session-1',
          },
        }),
      )
    })
  })
})
