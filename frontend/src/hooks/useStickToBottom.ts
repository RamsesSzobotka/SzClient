import { useEffect, useRef } from 'react'

import { isNearBottom } from '../lib/scroll'

// Follows new content only while the user stays at the bottom.
export function useStickToBottom<T extends HTMLElement>(signal: unknown) {
  const ref = useRef<T>(null)
  const stuckRef = useRef(true)

  useEffect(() => {
    const el = ref.current
    if (el && stuckRef.current) el.scrollTop = el.scrollHeight
  }, [signal])

  function onScroll() {
    const el = ref.current
    if (el) stuckRef.current = isNearBottom(el)
  }

  return { ref, onScroll }
}
