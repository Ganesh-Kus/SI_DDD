import { useEffect, useState } from 'react'
import Sparkline from '../charts/Sparkline'
import { getOHLCV, searchInstruments } from '../../lib/api'

export default function TickerStrip() {
  const [items, setItems] = useState<Array<{ symbol: string; x: string[]; y: number[] }>>([])
  useEffect(() => {
    let cancel = false
    async function load() {
      try {
        const r = await searchInstruments('')
        const list = (r.items?.map((it:any)=>it.symbol).filter(Boolean) as string[]).slice(0,10)
        const out: Array<{ symbol: string; x: string[]; y: number[] }> = []
        for (const s of list) {
          const o = await getOHLCV({ symbol: s, timeframe: '1m' })
          const n = o.time.length
          const x = n > 60 ? o.time.slice(n-60) : o.time
          const y = n > 60 ? o.close.slice(n-60) : o.close
          out.push({ symbol: s, x, y })
        }
        if (!cancel) setItems(out)
      } catch {}
    }
    load(); const id = setInterval(load, 15000)
    return () => { cancel = true; clearInterval(id) }
  }, [])
  return (
    <div className="border-b border-white/10 bg-[var(--tv-surface-2)]">
      <div className="overflow-x-auto whitespace-nowrap no-scrollbar py-2 px-3 flex gap-2">
        {items.map(i => (
          <div key={i.symbol} className="inline-flex items-center gap-2 px-2 py-1 rounded-lg border border-white/10 bg-white/[0.02]">
            <span className="text-xs text-[var(--tv-muted)] w-20">{i.symbol}</span>
            <div className="w-28"><Sparkline x={i.x} y={i.y} height={40} color={(i.y[i.y.length-1] - i.y[0]) >= 0 ? 'var(--tv-up)' : 'var(--tv-down)'} /></div>
            <span className="text-xs px-2 py-0.5 rounded-full border" style={{ color: (i.y[i.y.length-1] - i.y[0]) >= 0 ? 'var(--tv-up)' : 'var(--tv-down)', borderColor: 'var(--tv-border)' }}>
              {(((i.y[i.y.length-1] - i.y[0]) / (i.y[0] || 1)) * 100).toFixed(2)}%
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}
