import { Moon, Sun } from 'lucide-react'
import { useAppStore } from '../state/store'

function ModeToggle() {
  const theme = useAppStore(s => s.theme)
  const toggleTheme = useAppStore(s => s.toggleTheme)
  const isAlt = theme === 'alt'
  return (
    <button
      aria-label="Toggle theme"
      title="Toggle theme"
      onClick={toggleTheme}
      className="btn"
    >
      {isAlt ? <Sun size={16} /> : <Moon size={16} />}
    </button>
  )
}

export default ModeToggle
export { ModeToggle }
