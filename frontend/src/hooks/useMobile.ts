import { useEffect, useState } from 'react'
export function useIsMobile() {
  const [isMobile, set] = useState(false)
  useEffect(() => {
    const q = window.matchMedia('(max-width: 768px)')
    const f = () => set(q.matches)
    f(); q.addEventListener('change', f); return () => q.removeEventListener('change', f)
  }, [])
  return isMobile
}

