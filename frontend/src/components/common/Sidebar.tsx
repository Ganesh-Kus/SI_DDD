import { NavLink } from 'react-router-dom'

const linkBase = 'block px-3 py-2 rounded transition-colors'

export default function Sidebar() {
  return (
    <aside className="hidden md:block w-60 min-h-screen bg-[var(--tv-surface-2)] border-r border-white/10">
      <div className="p-4 text-sm font-semibold text-[var(--tv-muted)] tracking-wide">TRADERX</div>
      <nav className="px-3 pb-3 space-y-1 text-sm">
        {[
          { to: '/dashboard', label: 'Dashboard' },
          { to: '/backtest', label: 'Backtest Studio' },
          { to: '/replay', label: 'Replay' },
          { to: '/live', label: 'Live Trade' },
          { to: '/strategies', label: 'Strategy Library' },
        ].map(item => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) => [
              linkBase,
              isActive ? 'bg-white/[0.06] text-white border border-white/10' : 'hover:bg-white/[0.04] text-[var(--tv-text)]'
            ].join(' ')}
          >
            {item.label}
          </NavLink>
        ))}
      </nav>
    </aside>
  )
}
