import { useEffect, useMemo, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { apiRequest, downloadPaymentReceipt } from '../lib/api'
import { formatMoney, localDateString } from '../lib/format'

export function FeesPage() {
  const { token, organization } = useAuth()
  const currency = organization?.settings?.currency || 'INR'
  const money = (value) => formatMoney(value, currency)
  const { studentId: routeStudentId } = useParams()
  const [searchParams] = useSearchParams()
  const scopedStudentId = routeStudentId || searchParams.get('student_id') || ''
  const [students, setStudents] = useState([])
  const [fees, setFees] = useState([])
  const [payments, setPayments] = useState([])
  const [selectedFeeId, setSelectedFeeId] = useState('')
  const [feeType, setFeeType] = useState('one_time')
  const [feeForm, setFeeForm] = useState({ student_id: scopedStudentId, title: '', amount: '' })
  const [installments, setInstallments] = useState([{ due_date: '', amount: '' }])
  const [paymentForm, setPaymentForm] = useState({
    amount: '',
    method: 'Cash',
    payment_date: localDateString(),
    installment_id: '',
  })
  const [filters, setFilters] = useState({ from_date: '', to_date: '', method: '', status: '' })
  const [reversalReasons, setReversalReasons] = useState({})
  const [feeStatusFilter, setFeeStatusFilter] = useState('')
  const [summary, setSummary] = useState(null)
  const [notice, setNotice] = useState('')
  const [emailingId, setEmailingId] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const feeQuery = useMemo(() => {
    const params = new URLSearchParams()
    if (scopedStudentId) params.set('student_id', scopedStudentId)
    if (feeStatusFilter) params.set('status', feeStatusFilter)
    return params.toString()
  }, [scopedStudentId, feeStatusFilter])

  const paymentQuery = useMemo(() => {
    const params = new URLSearchParams()
    if (scopedStudentId) params.set('student_id', scopedStudentId)
    Object.entries(filters).forEach(([key, value]) => {
      if (value) params.set(key, value)
    })
    return params.toString()
  }, [filters, scopedStudentId])

  useEffect(() => {
    let active = true
    Promise.all([
      apiRequest('/students', { token }),
      apiRequest(`/fees${feeQuery ? `?${feeQuery}` : ''}`, { token }),
    ])
      .then(([studentData, feeData]) => {
        if (!active) return
        setStudents(studentData)
        setFees(feeData)
        setSelectedFeeId((current) => current || feeData[0]?.id || '')
        setFeeForm((current) => ({
          ...current,
          student_id: current.student_id || scopedStudentId || studentData[0]?.id || '',
        }))
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load fee records.')
      })

    return () => {
      active = false
    }
  }, [feeQuery, scopedStudentId, token])

  useEffect(() => {
    let active = true
    apiRequest(`/payments${paymentQuery ? `?${paymentQuery}` : ''}`, { token })
      .then((data) => {
        if (active) setPayments(data)
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load payment history.')
      })

    return () => {
      active = false
    }
  }, [paymentQuery, token])

  useEffect(() => {
    // Organization-wide totals (not shown on a single student's fee page).
    if (scopedStudentId) return undefined
    let active = true
    apiRequest('/fees/summary', { token })
      .then((data) => {
        if (active) setSummary(data)
      })
      .catch(() => {
        // Non-fatal: the fee table still loads.
      })
    return () => {
      active = false
    }
  }, [fees, scopedStudentId, token])

  const refreshFees = async () => {
    const data = await apiRequest(`/fees${feeQuery ? `?${feeQuery}` : ''}`, { token })
    setFees(data)
  }

  const refreshPayments = async () => {
    const data = await apiRequest(`/payments${paymentQuery ? `?${paymentQuery}` : ''}`, { token })
    setPayments(data)
  }

  const selectedFee = fees.find((fee) => fee.id === selectedFeeId)
  const installmentTotal = installments.reduce((sum, item) => sum + Number(item.amount || 0), 0)
  const installmentMismatch =
    feeType === 'installments' &&
    feeForm.amount !== '' &&
    Math.abs(installmentTotal - Number(feeForm.amount)) > 0.005

  const createFee = async (event) => {
    event.preventDefault()
    if (installmentMismatch) {
      setError('Installment amounts must add up to the total fee amount.')
      return
    }
    setBusy(true)
    setError('')
    try {
      const body = {
        ...feeForm,
        amount: Number(feeForm.amount),
        fee_type: feeType,
        installments:
          feeType === 'installments'
            ? installments.map((item) => ({ due_date: item.due_date, amount: Number(item.amount) }))
            : [],
      }
      const created = await apiRequest('/fees', { method: 'POST', token, body })
      setFeeForm((current) => ({ ...current, title: '', amount: '' }))
      setInstallments([{ due_date: '', amount: '' }])
      setSelectedFeeId(created.id)
      await refreshFees()
    } catch (err) {
      setError(err.message || 'Failed to create fee.')
    } finally {
      setBusy(false)
    }
  }

  const recordPayment = async (event) => {
    event.preventDefault()
    if (!selectedFee) return
    setBusy(true)
    setError('')
    try {
      await apiRequest(`/fees/${selectedFee.id}/payments`, {
        method: 'POST',
        token,
        body: {
          ...paymentForm,
          amount: Number(paymentForm.amount),
          installment_id:
            selectedFee.fee_type === 'installments'
              ? paymentForm.installment_id || undefined
              : undefined,
          idempotency_key: `manual-${Date.now()}-${Math.random().toString(36).slice(2)}`,
        },
      })
      setPaymentForm((current) => ({ ...current, amount: '' }))
      await Promise.all([refreshFees(), refreshPayments()])
    } catch (err) {
      setError(err.message || 'Failed to record payment.')
    } finally {
      setBusy(false)
    }
  }

  const reversePayment = async (payment) => {
    const reason = reversalReasons[payment.id]?.trim()
    if (!reason) return
    if (
      !window.confirm(
        `Reverse payment ${payment.receipt_number} of ${money(payment.amount)}? A reversal record will be added and the fee balance restored.`
      )
    ) {
      return
    }
    setBusy(true)
    setError('')
    try {
      await apiRequest(`/payments/${payment.id}/reverse`, {
        method: 'POST',
        token,
        body: { reason },
      })
      setReversalReasons((current) => ({ ...current, [payment.id]: '' }))
      await Promise.all([refreshFees(), refreshPayments()])
    } catch (err) {
      setError(err.message || 'Failed to reverse payment.')
    } finally {
      setBusy(false)
    }
  }

  const emailReceipt = async (payment) => {
    setError('')
    setNotice('')
    setEmailingId(payment.id)
    try {
      const delivery = await apiRequest(`/payments/${payment.id}/receipt/email`, {
        method: 'POST',
        token,
      })
      setNotice(
        delivery.status === 'failed'
          ? `Receipt email to ${delivery.recipient} failed. Check the SMTP settings and try again.`
          : `Receipt for ${payment.receipt_number} ${delivery.status === 'sent' ? 'sent' : 'queued'} to ${delivery.recipient}.`
      )
    } catch (err) {
      setError(err.message || 'Failed to email receipt.')
    } finally {
      setEmailingId('')
    }
  }

  const saveReceipt = async (payment) => {
    setError('')
    try {
      await downloadPaymentReceipt(payment.id, token)
    } catch (err) {
      setError(err.message || 'Failed to download receipt.')
    }
  }

  const updateInstallment = (index, key, value) => {
    setInstallments((current) =>
      current.map((item, itemIndex) => (itemIndex === index ? { ...item, [key]: value } : item))
    )
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold text-slate-900">Fees & Payments</h1>
        <p className="text-sm text-slate-600">
          Track fees and record payments received externally. No online payment processing is connected.
        </p>
      </header>

      {error ? (
        <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      ) : null}
      {notice ? (
        <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {notice}
        </div>
      ) : null}

      {summary && !scopedStudentId ? (
        <div className="grid gap-4 sm:grid-cols-2">
          <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <p className="text-sm font-medium text-slate-500">Collected</p>
            <p className="mt-1 text-2xl font-bold text-emerald-700">{money(summary.collected_revenue)}</p>
          </article>
          <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <p className="text-sm font-medium text-slate-500">Outstanding</p>
            <p className="mt-1 text-2xl font-bold text-amber-700">{money(summary.outstanding_fees)}</p>
          </article>
        </div>
      ) : null}

      <form onSubmit={createFee} className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-lg font-semibold">Create a fee</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <label className="text-sm font-medium text-slate-700">Student
            <select required value={feeForm.student_id} onChange={(event) => setFeeForm((current) => ({ ...current, student_id: event.target.value }))} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2">
              <option value="">Select student</option>
              {students.map((student) => <option key={student.id} value={student.id}>{student.student_name}</option>)}
            </select>
          </label>
          <label className="text-sm font-medium text-slate-700">Fee title
            <input required value={feeForm.title} onChange={(event) => setFeeForm((current) => ({ ...current, title: event.target.value }))} placeholder="Term tuition" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
          </label>
          <label className="text-sm font-medium text-slate-700">Fee type
            <select value={feeType} onChange={(event) => setFeeType(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2">
              <option value="one_time">One-time</option>
              <option value="installments">Installments</option>
            </select>
          </label>
          <label className="text-sm font-medium text-slate-700">Total amount
            <input required type="number" min="0.01" step="0.01" value={feeForm.amount} onChange={(event) => setFeeForm((current) => ({ ...current, amount: event.target.value }))} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
          </label>
        </div>
        {feeType === 'installments' ? (
          <div className="space-y-3">
            <h3 className="text-sm font-semibold text-slate-700">Installment schedule (amounts must total the fee)</h3>
            {installments.map((item, index) => (
              <div key={index} className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
                <label className="text-sm text-slate-700">Due date
                  <input required type="date" value={item.due_date} onChange={(event) => updateInstallment(index, 'due_date', event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
                </label>
                <label className="text-sm text-slate-700">Installment amount
                  <input required type="number" min="0.01" step="0.01" value={item.amount} onChange={(event) => updateInstallment(index, 'amount', event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
                </label>
                <button type="button" disabled={installments.length === 1} onClick={() => setInstallments((current) => current.filter((_, itemIndex) => itemIndex !== index))} className="self-end rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:opacity-40">Remove</button>
              </div>
            ))}
            <div className="flex flex-wrap items-center gap-3">
              <button type="button" onClick={() => setInstallments((current) => [...current, { due_date: '', amount: '' }])} className="rounded-lg border border-indigo-200 px-3 py-2 text-sm font-semibold text-indigo-700">Add installment</button>
              <span className={`text-sm ${installmentMismatch ? 'font-semibold text-red-700' : 'text-slate-600'}`}>
                Installments total {money(installmentTotal)}
                {feeForm.amount !== '' ? ` of ${money(feeForm.amount)}` : ''}
              </span>
            </div>
          </div>
        ) : null}
        <button disabled={busy || students.length === 0 || installmentMismatch} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{busy ? 'Saving...' : 'Create fee'}</button>
      </form>

      <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold">Fee records</h2>
            {scopedStudentId ? <Link to="/fees" className="text-sm text-indigo-700 hover:underline">View all students' fees</Link> : null}
          </div>
          <label className="text-sm text-slate-700">Status
            <select value={feeStatusFilter} onChange={(event) => setFeeStatusFilter(event.target.value)} className="ml-2 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm">
              <option value="">All</option>
              <option value="unpaid">Unpaid</option>
              <option value="partial">Partially paid</option>
              <option value="paid">Paid</option>
            </select>
          </label>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-3 py-3">Student / fee</th><th className="px-3 py-3">Type</th><th className="px-3 py-3">Total</th><th className="px-3 py-3">Paid</th><th className="px-3 py-3">Outstanding</th><th className="px-3 py-3">Status</th><th className="px-3 py-3">Details</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {fees.map((fee) => (
                <tr key={fee.id}>
                  <td className="px-3 py-3"><Link to={`/students/${fee.student_id}/fees`} className="font-medium text-indigo-700 hover:underline">{fee.student_name}</Link><div className="text-slate-500">{fee.title}</div></td>
                  <td className="px-3 py-3">{fee.fee_type === 'one_time' ? 'One-time' : 'Installments'}</td>
                  <td className="px-3 py-3">{money(fee.amount)}</td>
                  <td className="px-3 py-3">{money(fee.total_paid)}</td>
                  <td className="px-3 py-3">{money(fee.outstanding_amount)}</td>
                  <td className="px-3 py-3 capitalize">{fee.status}</td>
                  <td className="px-3 py-3"><button type="button" onClick={() => { setSelectedFeeId(fee.id); setPaymentForm((current) => ({ ...current, amount: '', installment_id: '' })) }} className={`font-semibold hover:underline ${fee.id === selectedFeeId ? 'text-slate-900' : 'text-indigo-700'}`}>{fee.id === selectedFeeId ? 'Selected' : 'View / record'}</button></td>
                </tr>
              ))}
              {fees.length === 0 ? <tr><td colSpan="7" className="px-3 py-6 text-center text-slate-500">No fees recorded yet.</td></tr> : null}
            </tbody>
          </table>
        </div>
      </section>

      {selectedFee ? (
        <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div>
            <h2 className="text-lg font-semibold">Record a payment · {selectedFee.title}</h2>
            <p className="text-sm text-slate-600">{selectedFee.student_name} · Outstanding {money(selectedFee.outstanding_amount)}</p>
          </div>
          {selectedFee.installments.length > 1 ? (
            <div className="overflow-x-auto rounded-lg border border-slate-200">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-3 py-2">Due date</th><th className="px-3 py-2">Amount</th><th className="px-3 py-2">Paid</th><th className="px-3 py-2">Balance</th></tr></thead>
                <tbody className="divide-y divide-slate-100">{selectedFee.installments.map((item) => <tr key={item.id}><td className="px-3 py-2">{item.due_date}</td><td className="px-3 py-2">{money(item.amount)}</td><td className="px-3 py-2">{money(item.paid_amount)}</td><td className="px-3 py-2">{money(item.outstanding_amount)}</td></tr>)}</tbody>
              </table>
            </div>
          ) : null}
          <form onSubmit={recordPayment} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <label className="text-sm font-medium text-slate-700">Amount received
              <input required type="number" min="0.01" max={selectedFee.outstanding_amount} step="0.01" value={paymentForm.amount} onChange={(event) => setPaymentForm((current) => ({ ...current, amount: event.target.value }))} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
            </label>
            {selectedFee.installments.length > 1 ? (
              <label className="text-sm font-medium text-slate-700">Installment
                <select required value={selectedFee.installments.some((item) => item.id === paymentForm.installment_id) ? paymentForm.installment_id : ''} onChange={(event) => setPaymentForm((current) => ({ ...current, installment_id: event.target.value }))} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2">
                  <option value="">Select installment</option>
                  {selectedFee.installments.filter((item) => item.outstanding_amount > 0).map((item, index) => <option key={item.id} value={item.id}>Installment {index + 1} · balance {money(item.outstanding_amount)}</option>)}
                </select>
              </label>
            ) : null}
            <label className="text-sm font-medium text-slate-700">Method
              <select value={paymentForm.method} onChange={(event) => setPaymentForm((current) => ({ ...current, method: event.target.value }))} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2">{['Cash', 'UPI', 'Bank Transfer', 'Other'].map((method) => <option key={method}>{method}</option>)}</select>
            </label>
            <label className="text-sm font-medium text-slate-700">Payment date
              <input required type="date" value={paymentForm.payment_date} onChange={(event) => setPaymentForm((current) => ({ ...current, payment_date: event.target.value }))} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
            </label>
            <button disabled={busy || selectedFee.outstanding_amount <= 0} className="self-end rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{busy ? 'Saving...' : 'Record payment'}</button>
          </form>
        </section>
      ) : null}

      <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div>
          <h2 className="text-lg font-semibold">Payment history</h2>
          <p className="text-sm text-slate-600">Confirmed records are immutable. Use a reversal record to correct an entry.</p>
        </div>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <label className="text-sm text-slate-700">From date<input type="date" value={filters.from_date} onChange={(event) => setFilters((current) => ({ ...current, from_date: event.target.value }))} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" /></label>
          <label className="text-sm text-slate-700">To date<input type="date" value={filters.to_date} onChange={(event) => setFilters((current) => ({ ...current, to_date: event.target.value }))} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" /></label>
          <label className="text-sm text-slate-700">Method<select value={filters.method} onChange={(event) => setFilters((current) => ({ ...current, method: event.target.value }))} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2"><option value="">All methods</option>{['Cash', 'UPI', 'Bank Transfer', 'Other'].map((method) => <option key={method}>{method}</option>)}</select></label>
          <label className="text-sm text-slate-700">Status<select value={filters.status} onChange={(event) => setFilters((current) => ({ ...current, status: event.target.value }))} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2"><option value="">All statuses</option><option value="confirmed">Confirmed</option><option value="reversed">Reversed</option></select></label>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-3 py-3">Date / student</th><th className="px-3 py-3">Fee</th><th className="px-3 py-3">Amount</th><th className="px-3 py-3">Method</th><th className="px-3 py-3">Receipt / status</th><th className="px-3 py-3">Actions</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {payments.map((payment) => (
                <tr key={payment.id}>
                  <td className="px-3 py-3">{payment.payment_date}<div className="text-slate-500">{payment.student_name}</div></td>
                  <td className="px-3 py-3">{payment.fee_title}</td>
                  <td className="px-3 py-3">{money(payment.amount)}{payment.record_type === 'reversal' ? ' (reversal)' : ''}</td>
                  <td className="px-3 py-3">{payment.method}</td>
                  <td className="px-3 py-3"><div className="font-mono text-xs">{payment.receipt_number}</div><div className="capitalize text-slate-500">{payment.status}</div></td>
                  <td className="space-y-2 px-3 py-3">
                    {payment.record_type === 'payment' ? (
                      <div className="flex flex-wrap gap-3">
                        <button type="button" onClick={() => saveReceipt(payment)} className="text-xs font-semibold text-indigo-700 hover:underline">Download receipt</button>
                        <button type="button" disabled={emailingId === payment.id} onClick={() => emailReceipt(payment)} className="text-xs font-semibold text-indigo-700 hover:underline disabled:opacity-50">{emailingId === payment.id ? 'Sending...' : 'Email receipt'}</button>
                      </div>
                    ) : null}
                    {payment.record_type === 'payment' && payment.status === 'confirmed' ? (
                      <div className="flex items-center gap-2">
                        <input aria-label={`Reversal reason for ${payment.receipt_number}`} value={reversalReasons[payment.id] || ''} onChange={(event) => setReversalReasons((current) => ({ ...current, [payment.id]: event.target.value }))} placeholder="Reason" className="w-28 rounded border border-slate-300 px-2 py-1 text-xs" />
                        <button type="button" disabled={busy || !reversalReasons[payment.id]?.trim()} onClick={() => reversePayment(payment)} className="text-xs font-semibold text-red-700 disabled:opacity-40">Reverse</button>
                      </div>
                    ) : null}
                  </td>
                </tr>
              ))}
              {payments.length === 0 ? <tr><td colSpan="6" className="px-3 py-6 text-center text-slate-500">No payment records match these filters.</td></tr> : null}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}
