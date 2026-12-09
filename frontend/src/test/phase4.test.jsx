import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AcademicsPage } from '../pages/AcademicsPage'
import { BatchesPage } from '../pages/BatchesPage'

const mockApiRequest = vi.fn()

vi.mock('../lib/api', () => ({
  apiRequest: (...args) => mockApiRequest(...args),
}))

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({ token: 'test-token' }),
}))

describe('Phase 4 academic management screens', () => {
  beforeEach(() => {
    mockApiRequest.mockReset()
  })

  it('creates a batch and assigns an enrolled student', async () => {
    const batch = {
      id: 'b1',
      name: 'Evening Algebra',
      subject: 'Mathematics',
      grade: 'Grade 10',
      schedule: 'Mon/Wed 5 PM',
      capacity: 2,
      assigned_tutor: 'Ms. Rao',
      enrolled_student_count: 0,
      student_ids: [],
    }
    mockApiRequest.mockImplementation(async (path, options = {}) => {
      if (path === '/batches' && options.method === 'POST') return batch
      if (path === '/batches') return [batch]
      if (path === '/students') return [{ id: 's1', student_name: 'Aarav Mehta' }]
      if (path === '/batches/b1/students' && options.method === 'POST') return { ...batch, student_ids: ['s1'], enrolled_student_count: 1 }
      return []
    })

    render(<MemoryRouter><BatchesPage /></MemoryRouter>)
    fireEvent.change(await screen.findByPlaceholderText('Evening Algebra'), { target: { value: 'Evening Algebra' } })
    fireEvent.change(screen.getByPlaceholderText('Mathematics'), { target: { value: 'Mathematics' } })
    fireEvent.change(screen.getByPlaceholderText('Grade 10'), { target: { value: 'Grade 10' } })
    fireEvent.change(screen.getByPlaceholderText('Mon/Wed 5:00 PM'), { target: { value: 'Mon/Wed 5 PM' } })
    fireEvent.change(screen.getByPlaceholderText('Tutor name'), { target: { value: 'Ms. Rao' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create batch' }))

    expect(await screen.findByText('Evening Algebra')).toBeInTheDocument()
    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith(
        '/batches',
        expect.objectContaining({
          method: 'POST',
          body: expect.objectContaining({ name: 'Evening Algebra', capacity: 10 }),
        })
      )
    })
    fireEvent.change(screen.getByLabelText('Student to assign to Evening Algebra'), { target: { value: 's1' } })
    fireEvent.click(screen.getByRole('button', { name: 'Assign' }))
    await waitFor(() => expect(mockApiRequest).toHaveBeenCalledWith(
      '/batches/b1/students',
      expect.objectContaining({ method: 'POST', body: { student_id: 's1' } })
    ))
  })

  it('records marks and displays calculated student performance history', async () => {
    const test = {
      id: 't1',
      batch_id: 'b1',
      batch_name: 'Evening Algebra',
      title: 'Algebra Quiz',
      test_date: '2026-12-01',
      max_marks: 20,
    }
    const result = {
      id: 'r1',
      test_id: 't1',
      student_id: 's1',
      student_name: 'Aarav Mehta',
      test_title: 'Algebra Quiz',
      test_date: '2026-12-01',
      marks: 15,
      max_marks: 20,
      percentage: 75,
    }
    mockApiRequest.mockImplementation(async (path, options = {}) => {
      if (path === '/batches') return [{ id: 'b1', name: 'Evening Algebra' }]
      if (path === '/students') return [{ id: 's1', student_name: 'Aarav Mehta', grade: 'Grade 10' }]
      if (path === '/tests') return [test]
      if (path === '/batches/b1/students') return [{ id: 's1', student_name: 'Aarav Mehta' }]
      if (path === '/tests/t1/results' && options.method === 'POST') return result
      if (path === '/tests/t1/results') return []
      if (path === '/students/s1/performance') return {
        student_id: 's1',
        student_name: 'Aarav Mehta',
        average_percentage: 75,
        trend: [{ test_id: 't1', test_title: 'Algebra Quiz', test_date: '2026-12-01', marks: 15, max_marks: 20, percentage: 75 }],
      }
      return {}
    })

    render(<MemoryRouter><AcademicsPage /></MemoryRouter>)
    const marksInput = await screen.findByLabelText('Marks for Aarav Mehta')
    fireEvent.change(marksInput, { target: { value: '15' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save marks' }))

    await waitFor(() => expect(mockApiRequest).toHaveBeenCalledWith(
      '/tests/t1/results',
      expect.objectContaining({ method: 'POST', body: { student_id: 's1', marks: 15 } })
    ))
    expect((await screen.findAllByText('75%')).length).toBeGreaterThan(0)
    expect(screen.getByText('Algebra Quiz')).toBeInTheDocument()
  })
})
