import { useEffect, useMemo, useState } from 'react'
import { searchInstruments, getOHLCV } from '../../lib/api'

export default function TopMovers() {
  const [symbols, setSymbols] = useState<string[]>([])
  const [items, setItems] = useState<Array<{ symbol: string; change: number }>>([])
  useEffect(() => {
    let ignore = false
    searchInstruments('').then(r => {
      if (ignore) return
      const list = r.items?.map((it:any)=>it.symbol).filter(Boolean) as string[]
      setSymbols(list?.slice(0,20) || [])
    }).catch(()=>{})
    return () => { ignore = true }
  }, [])
  useEffect(() => {
    let cancel = false
    async function load() {
      const out: Array<{ symbol: string; change: number }> = []
      for (const s of symbols) {
        try {
          const o = await getOHLCV({ symbol: s, timeframe: '1d' })
          const n = o.close.length
          if (n >= 2) {
            const ch = ((o.close[n-1] - o.close[n-2]) / (o.close[n-2] || 1)) * 100
            out.push({ symbol: s, change: ch })
          }
        } catch {}
      }
      out.sort((a,b)=>Math.abs(b.change)-Math.abs(a.change))
      if (!cancel) setItems(out.slice(0,6))
    }
    if (symbols.length) { load(); const id = setInterval(load, 15000); return () => { cancel = true; clearInterval(id) } }
  }, [symbols])
  const movers = items
  return (
    <div className="card p-0 overflow-hidden">
      <div className="px-3 py-2 text-xs text-[var(--tv-muted)]" style={{ background: 'var(--tv-grad-1)' }}>Top Movers</div>
      <div className="p-2 grid grid-cols-2 md:grid-cols-3 gap-2">
        {movers.map(m => (
          <div key={m.symbol} className="px-2 py-1 rounded border border-white/10 bg-white/[0.02] flex items-center justify-between text-sm">
            <span className="text-[var(--tv-muted)]">{m.symbol}</span>
            <span style={{ color: m.change>=0?'var(--tv-up)':'var(--tv-down)' }}>{m.change>=0?'+':''}{m.change.toFixed(2)}%</span>
          </div>
        ))}
      </div>
    </div>
  )
}
