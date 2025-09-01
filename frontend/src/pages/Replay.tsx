import { Suspense, useEffect, useMemo, useRef, useState, lazy } from 'react'
import Skeleton from '../components/common/Skeleton'
const Candles = lazy(() => import('../components/charts/Candles'))
const EquityCurve = lazy(() => import('../components/charts/EquityCurve'))
import { useAppStore } from '../state/store'
import { useOHLCV } from '../hooks/useOHLCV'

export default function Replay() {
  const symbol = useAppStore(s => s.symbol)
  const { data: base } = useOHLCV(symbol, '1T')
  const [idx, setIdx] = useState(200)
  const [speed, setSpeed] = useState(5)
  const timer = useRef<number | null>(null)

  useEffect(() => {
    if (!base) return
    if (timer.current) window.clearInterval(timer.current)
    timer.current = window.setInterval(() => setIdx(i => Math.min((base.time.length || 1) - 1, i + 1)), 1000 / speed)
    return () => { if (timer.current) window.clearInterval(timer.current) }
  }, [speed, base])

  const slice = {
    time: (base?.time || []).slice(0, idx),
    open: (base?.open || []).slice(0, idx),
    high: (base?.high || []).slice(0, idx),
    low: (base?.low || []).slice(0, idx),
    close: (base?.close || []).slice(0, idx),
    volume: (base?.volume || []).slice(0, idx),
  }
  const pnl = useMemo(() => {
    const x = slice.time
    const c = slice.close
    const y: number[] = []
    let eq = 100000
    for (let i=0;i<c.length;i++) {
      if (i===0) { y.push(eq); continue }
      const r = c[i-1] ? (c[i]-c[i-1]) / c[i-1] : 0
      eq = eq * (1+r)
      y.push(eq)
    }
    return { x, y }
  }, [slice.time.length])

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
        <div className="card p-3 col-span-1 md:col-span-3">
          <Suspense fallback={<Skeleton className="h-[360px] w-full" /> }>
            <Candles data={slice} />
          </Suspense>
        </div>
        <div className="card p-3 col-span-1">
          <Suspense fallback={<Skeleton className="h-[200px] w-full" /> }>
            <EquityCurve x={pnl.x} y={pnl.y} />
          </Suspense>
        </div>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="card p-3">
          <div className="font-semibold mb-2">Paper Ticket</div>
          <TicketForm />
        </div>
        <div className="card p-3">
          <div className="font-semibold mb-2">Playback</div>
          <div className="flex items-center gap-2">
            <button className="px-2 py-1 border border-white/10 rounded" onClick={() => setIdx(i => Math.max(1, i - 1))}>Step ←</button>
            <button className="px-2 py-1 border border-white/10 rounded" onClick={() => setIdx(i => Math.min((base?.time.length || 0) - 1, i + 1))}>Step →</button>
            <label className="ml-2">Speed</label>
            <input type="range" min={1} max={50} value={speed} onChange={e => setSpeed(Number(e.target.value))} />
          </div>
        </div>
        <div className="card p-3">
          <div className="font-semibold mb-2">Event Log</div>
          <div className="text-sm text-[var(--tv-muted)]">Orders and signals would appear here.</div>
        </div>
      </div>
    </div>
  )
}

function TicketForm() {
  return (
    <form className="text-sm space-y-2">
      <div className="flex gap-2">
        <label className="w-24">Qty</label>
        <input className="flex-1 bg-transparent border border-white/10 rounded px-2 py-1" defaultValue={1} />
      </div>
      <div className="flex gap-2">
        <label className="w-24">Type</label>
        <select className="flex-1 bg-transparent border border-white/10 rounded px-2 py-1"><option>Market</option><option>Limit</option></select>
      </div>
      <div className="flex gap-2">
        <label className="w-24">SL/TP</label>
        <input className="flex-1 bg-transparent border border-white/10 rounded px-2 py-1" placeholder="e.g., SL 1%, TP 2%" />
      </div>
      <div className="flex gap-2">
        <button type="button" className="px-3 py-2 border border-white/10 rounded">Buy</button>
        <button type="button" className="px-3 py-2 border border-white/10 rounded">Sell</button>
      </div>
    </form>
  )
}
