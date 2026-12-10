import { useEffect, useState } from 'react'

/**
 * Return `value` once it has stopped changing for `delay` ms.
 * Used for search boxes so a request is sent after typing pauses,
 * not on every keystroke.
 */
export function useDebouncedValue(value, delay = 300) {
  const [debounced, setDebounced] = useState(value)

  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delay)
    return () => window.clearTimeout(timer)
  }, [value, delay])

  return debounced
}
