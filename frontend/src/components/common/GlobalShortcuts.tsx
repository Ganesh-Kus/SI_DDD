import { useEffect } from 'react'
import { useAppStore } from '../../state/store'

export default function GlobalShortcuts() {
  const toggleTheme = useAppStore(s => s.toggleTheme)
  const toggleAccent = useAppStore(s => s.toggleAccent)
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.target && (e.target as HTMLElement).tagName === 'INPUT') return
      if (e.code === 'KeyT') { toggleTheme(); e.preventDefault() }
      if (e.code === 'KeyA') { toggleAccent(); e.preventDefault() }
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [toggleTheme, toggleAccent])
  return null
}

