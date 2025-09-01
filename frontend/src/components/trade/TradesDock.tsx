import type { Trade } from '../../types'

export default function TradesDock({ trades }: { trades: Trade[] }) {
  const { data, filterSide, setFilterSide, query, setQuery } = useTradesFilter(trades)
  return (
    <div className="card p-0 overflow-hidden">
      <div className="px-3 py-2 text-xs text-[var(--tv-muted)]" style={{ background: 'var(--tv-grad-1)' }}>Trades</div>
      <div className="p-2 flex items-center gap-2 text-xs border-b border-white/10">
        <button onClick={() => setFilterSide('all')} className={`px-2 py-1 rounded border ${filterSide==='all'?'border-[var(--tv-accent)] text-[var(--tv-accent)]':'border-white/10 hover:bg-white/5'}`}>All</button>
        <button onClick={() => setFilterSide('long')} className={`px-2 py-1 rounded border ${filterSide==='long'?'border-[var(--tv-up)] text-[var(--tv-up)]':'border-white/10 hover:bg-white/5'}`}>Long</button>
        <button onClick={() => setFilterSide('short')} className={`px-2 py-1 rounded border ${filterSide==='short'?'border-[var(--tv-down)] text-[var(--tv-down)]':'border-white/10 hover:bg-white/5'}`}>Short</button>
        <input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search..." className="ml-auto bg-transparent border border-white/10 rounded px-2 py-1" />
      </div>
      <div className="max-h-[280px] overflow-auto text-xs">
        <table className="w-full border-collapse">
          <thead className="sticky top-0 bg-[var(--tv-surface)]">
            <tr className="border-b border-white/10">
              {['time','side','qty','price','pnl'].map(h => <th key={h} className="px-2 py-1 text-left font-medium text-[var(--tv-muted)]">{h}</th>)}
            </tr>
          </thead>
          <tbody>
            {data.map(t => (
              <tr key={t.id} className="border-b border-white/5">
                <td className="px-2 py-1">{shortTs(t.exitTime || t.entryTime)}</td>
                <td className="px-2 py-1" style={{ color: t.side==='long' ? 'var(--tv-up)' : 'var(--tv-down)' }}>{t.side}</td>
                <td className="px-2 py-1">{t.qty}</td>
                <td className="px-2 py-1">{fmtN(t.exit ?? t.entry)}</td>
                <td className="px-2 py-1" style={{ color: (t.net ?? t.gross ?? 0) >= 0 ? 'var(--tv-up)' : 'var(--tv-down)' }}>{fmtN(t.net ?? t.gross ?? 0)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function shortTs(iso?: string) {
  try { return iso ? new Date(iso).toLocaleTimeString() : '-' } catch { return '-' }
}
function fmtN(n: number) { return Math.abs(n) >= 1000 ? n.toFixed(0) : n.toFixed(2) }

import { useMemo, useState } from 'react'
function useTradesFilter(trades: Trade[]) {
  const [filterSide, setFilterSide] = useState<'all'|'long'|'short'>('all')
  const [query, setQuery] = useState('')
  const data = useMemo(() => {
    return trades.filter(t => {
      if (filterSide !== 'all' && t.side !== filterSide) return false
      if (query) {
        const q = query.toLowerCase()
        return t.id.toLowerCase().includes(q)
      }
      return true
    })
  }, [trades, filterSide, query])
  return { data, filterSide, setFilterSide, query, setQuery }
}
