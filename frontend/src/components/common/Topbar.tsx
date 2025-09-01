import { useAppStore } from '../../state/store'
import { useEffect, useState } from 'react'
import { searchInstruments } from '../../lib/api'
import ModeToggle from '../ModeToggle'

const defaults = ['RELIANCE', 'TCS', 'INFY', 'HDFCBANK']
const intervals = ['1m', '5m', '15m', '1h', '1d']

export default function Topbar() {
  const symbol = useAppStore(s => s.symbol)
  const interval = useAppStore(s => s.interval)
  const setSymbol = useAppStore(s => s.setSymbol)
  const setInterval = useAppStore(s => s.setInterval)
  const toggleAccent = useAppStore(s => s.toggleAccent)
  const [symbols, setSymbols] = useState<string[]>(defaults)
  useEffect(() => {
    let ignore = false
    searchInstruments('').then(r => {
      if (ignore) return
      const list = r.items?.map(it => it.symbol).filter(Boolean) as string[]
      if (list && list.length) setSymbols(list)
    }).catch(()=>{})
    return () => { ignore = true }
  }, [])

  return (
    <header className="sticky top-0 z-10 backdrop-blur supports-[backdrop-filter]:bg-black/30 bg-black/20 border-b border-white/10">
      <div className="flex items-center justify-between px-3 py-2 text-sm">
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-2 px-2 py-1 rounded-lg border border-white/10 bg-white/[0.02]">
            <span className="text-[var(--tv-muted)]">Symbol</span>
            <select className="bg-transparent outline-none" value={symbol} onChange={e => setSymbol(e.target.value)}>
              {symbols.map(s => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>
          <div className="flex items-center gap-2 px-2 py-1 rounded-lg border border-white/10 bg-white/[0.02]">
            <span className="text-[var(--tv-muted)]">Interval</span>
            <select className="bg-transparent outline-none" value={interval} onChange={e => setInterval(e.target.value)}>
              {intervals.map(i => <option key={i} value={i}>{i}</option>)}
            </select>
          </div>
          <button className="btn">Save View</button>
        </div>
        <div className="flex items-center gap-2">
          <ModeToggle />
          <button className="btn" onClick={toggleAccent}>Accent</button>
          <div className="w-7 h-7 rounded-full border border-white/10 bg-[var(--tv-surface-2)]" />
        </div>
      </div>
    </header>
  )
}
