import { useEffect, useState } from 'react'
import WatchlistCards from '../components/watchlist/WatchlistCards'

export default function Dashboard() {
  const [kpis, setKpis] = useState<{ netPnL: number; openRisk: number; positions: number; orders: number }>({ netPnL: 0, openRisk: 0, positions: 0, orders: 0 })
  useEffect(() => {
    let cancel = false
    async function load() {
      try {
        const res = await fetch(`${import.meta.env.VITE_API_BASE || 'http://localhost:8000'}/api/summary`)
        if (!res.ok) return
        const j = await res.json()
        if (!cancel) setKpis({ netPnL: j.net_pnl || 0, openRisk: 0, positions: j.positions || 0, orders: j.orders || 0 })
      } catch {}
    }
    load(); const id = setInterval(load, 10000); return () => { cancel = true; clearInterval(id) }
  }, [])

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <StatsCard title="Net P&L" value={fmtPnL(kpis.netPnL)} accent={kpis.netPnL >= 0 ? 'var(--tv-up)' : 'var(--tv-down)'} />
        <StatsCard title="Open Risk" value={fmtMoney(kpis.openRisk)} />
        <StatsCard title="Positions" value={String(kpis.positions)} />
        <StatsCard title="Orders" value={String(kpis.orders)} />
      </div>
      <WatchlistCards />
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div className="card p-3">Top Movers</div>
        <div className="card p-3">Recent Runs</div>
      </div>
    </div>
  )
}

function StatsCard({ title, value, accent }: { title: string; value: string; accent?: string }) {
  return (
    <div className="card p-0 overflow-hidden">
      <div className="px-3 py-2 text-xs text-[var(--tv-muted)]" style={{ background: 'var(--tv-grad-1)' }}>{title}</div>
      <div className="px-3 pb-3 pt-2 text-xl font-semibold" style={accent ? { color: accent } : undefined}>{value}</div>
    </div>
  )
}

function fmtPnL(n: number) {
  const sign = n >= 0 ? '+' : ''
  return `${sign}${fmtMoney(n)}`
}
function fmtMoney(n: number) {
  const abs = Math.abs(n)
  if (abs >= 1e7) return `${n < 0 ? '-' : ''}₹${(abs/1e7).toFixed(1)}Cr`
  if (abs >= 1e5) return `${n < 0 ? '-' : ''}₹${(abs/1e5).toFixed(1)}L`
  return `${n < 0 ? '-' : ''}₹${abs.toFixed(0)}`
}
