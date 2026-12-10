/**
 * Today's date as YYYY-MM-DD in the user's local timezone.
 * (`toISOString()` uses UTC, which gives yesterday's date in IST before 5:30 AM.)
 */
export function localDateString(date = new Date()) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

/** First day of the current month as YYYY-MM-DD (local time). */
export function monthStartString(date = new Date()) {
  return `${localDateString(date).slice(0, 7)}-01`
}

/** Format an amount in the organization's currency, falling back to a plain number. */
export function formatMoney(amount, currency = 'INR') {
  const value = Number(amount || 0)
  try {
    return new Intl.NumberFormat(undefined, {
      style: 'currency',
      currency,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(value)
  } catch {
    return `${currency} ${value.toFixed(2)}`
  }
}
