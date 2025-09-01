import Sparkline from '../charts/Sparkline'
import { useEffect, useState } from 'react'
import { searchInstruments } from '../../lib/api'

import { useMemo } from 'react'
import { getOHLCV } from '../../lib/api'

export default function WatchlistCards() {
  const [symbols, setSymbols] = useState<string[]>(['RELIANCE','TCS','INFY','HDFCBANK','ICICIBANK','SBIN'])
  const [series, setSeries] = useState<Array<{ symbol: string; x: string[]; y: number[] }>>([])
  useEffect(() => {
    let ignore = false
    searchInstruments('').then(r => {
      if (ignore) return
      const list = r.items?.map((it:any)=>it.symbol).filter(Boolean) as string[]
      if (list && list.length) setSymbols(list.slice(0,6))
    }).catch(()=>{})
    return () => { ignore = true }
  }, [])
  useEffect(() => {
    let cancel = false
    async function load() {
      const out: Array<{ symbol: string; x: string[]; y: number[] }> = []
      for (const s of symbols) {
        try {
          const o = await getOHLCV({ symbol: s, timeframe: '1m' })
          const n = o.time.length
          const x = n > 120 ? o.time.slice(n-120) : o.time
          const y = n > 120 ? o.close.slice(n-120) : o.close
          out.push({ symbol: s, x, y })
        } catch {}
      }
      if (!cancel) setSeries(out)
    }
    load()
    const id = setInterval(load, 10000)
    return () => { cancel = true; clearInterval(id) }
  }, [symbols])
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
      {series.map(w => (
        <div key={w.symbol} className="card p-0 overflow-hidden">
          <div className="px-3 py-2 text-xs text-[var(--tv-muted)]" style={{ background: 'var(--tv-grad-1)' }}>{w.symbol}</div>
          <div className="p-3 flex items-center gap-3">
            <div className="flex-1">
              <Sparkline x={w.x} y={w.y} height={60} color={(w.y[w.y.length-1] - w.y[0]) >= 0 ? 'var(--tv-up)' : 'var(--tv-down)'} />
            </div>
            <div className="text-right">
              <div className="text-sm">₹{(w.y[w.y.length-1] ?? 0).toFixed(2)}</div>
              <div className="text-xs" style={{ color: (w.y[w.y.length-1] - w.y[0]) >= 0 ? 'var(--tv-up)' : 'var(--tv-down)' }}>
                {(((w.y[w.y.length-1] - w.y[0]) / (w.y[0] || 1)) * 100).toFixed(2)}%
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  )
}
