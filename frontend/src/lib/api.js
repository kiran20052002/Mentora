const configuredApiBaseUrl = import.meta.env.VITE_API_BASE_URL

if (!configuredApiBaseUrl) {
  throw new Error(
    'VITE_API_BASE_URL is not configured. Add it to frontend/.env.'
  )
}

export const API_BASE_URL = configuredApiBaseUrl.replace(/\/+$/, '')

export async function apiRequest(path, options = {}) {
  const { token, body, headers = {}, ...rest } = options
  const requestHeaders = {
    ...headers,
  }

  if (body !== undefined) {
    requestHeaders['Content-Type'] = 'application/json'
  }
  if (token) {
    requestHeaders.Authorization = `Bearer ${token}`
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: requestHeaders,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })

  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const message =
      data?.error?.message ||
      data?.detail ||
      `Request failed with status ${response.status}`
    const err = new Error(message)
    err.status = response.status
    err.code = data?.error?.code
    err.details = data?.error?.details
    throw err
  }

  return data
}

export async function downloadPaymentReceipt(paymentId, token) {
  const response = await fetch(
    `${API_BASE_URL}/payments/${encodeURIComponent(paymentId)}/receipt`,
    { headers: { Authorization: `Bearer ${token}` } }
  )

  if (!response.ok) {
    const data = await response.json().catch(() => null)
    throw new Error(
      data?.error?.message ||
        data?.detail ||
        `Request failed with status ${response.status}`
    )
  }

  const url = window.URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = `receipt-${paymentId}.html`
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(url)
}

export async function downloadAnalyticsCsv(path, token) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { Authorization: `Bearer ${token}` },
  })

  if (!response.ok) {
    const data = await response.json().catch(() => null)
    throw new Error(
      data?.error?.message ||
        data?.detail ||
        `Request failed with status ${response.status}`
    )
  }

  const url = window.URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  const filename = response.headers
    .get('Content-Disposition')
    ?.match(/filename="?([^";]+)"?/i)?.[1]
  link.download = filename || 'analytics.csv'
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(url)
}
