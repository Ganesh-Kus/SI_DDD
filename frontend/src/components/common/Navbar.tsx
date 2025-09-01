import { Bell, Search } from 'lucide-react'

export default function Navbar() {
  return (
    <nav className="sticky top-0 z-20 border-b border-white/10 bg-[var(--tv-surface-2)]/90 backdrop-blur">
      <div className="flex items-center gap-3 px-3 py-2">
        <div className="text-sm font-semibold tracking-wide">TRADERX</div>
        <div className="flex-1" />
        <div className="hidden md:flex items-center gap-2">
          <div className="flex items-center gap-2 px-2 py-1 rounded-lg border border-white/10 bg-white/[0.02]">
            <Search size={14} className="text-[var(--tv-muted)]" />
            <input className="bg-transparent outline-none text-sm" placeholder="Search instruments..." />
          </div>
          <button className="btn" title="Notifications"><Bell size={16} /></button>
          <div className="w-7 h-7 rounded-full border border-white/10 bg-[var(--tv-surface)]" />
        </div>
      </div>
    </nav>
  )
}

