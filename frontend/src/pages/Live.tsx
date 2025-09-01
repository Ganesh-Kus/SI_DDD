import { Suspense, useEffect, useMemo, useState, lazy } from 'react'
import Sparkline from '../components/charts/Sparkline'
import OrderBook from '../components/trade/OrderBook'
import OrderTicket from '../components/trade/OrderTicket'
import TradesDock from '../components/trade/TradesDock'
import ChartHeader from '../components/charts/ChartHeader'
import Skeleton from '../components/common/Skeleton'
const Candles = lazy(() => import('../components/charts/Candles'))
import { useSelection } from '../state/selection'
import { getOHLCV } from '../lib/api'
import { equityToDrawdown } from '../lib/math'
import { searchInstruments } from '../lib/api'
import { useAppStore } from '../state/store'
import { useEffect as useEffectReact } from 'react'
import { useState as useStateReact } from 'react'
import { useRef as useRefReact } from 'react'
import { useOHLCV } from '../hooks/useOHLCV'

export default function Live() {
  const [connected, setConnected] = useState(false)
  const [eq, setEq] = useState<{ x: string[]; y: number[] }>({ x: [], y: [] })
  const [ob, setOb] = useState<{ bids: any[]; asks: any[]; mid?: number }>({ bids: [], asks: [] })
  const tfMap: Record<string, string> = { '1m':'1T','5m':'5T','15m':'15T','30m':'30T','1h':'1H','1d':'1D' }
  const { data: apiOHLC } = useOHLCV('RELIANCE', tfMap['1m'])
  const ohlc = useMemo(() => apiOHLC ?? { time: [], open: [], high: [], low: [], close: [], volume: [] as number[] }, [apiOHLC])
  const selectedTradeId = useSelection(s => s.selectedTradeId)
  const setSelectedTradeId = useSelection(s => s.setSelectedTradeId)
  useEffect(() => {
    // derive equity from close series
    const x = ohlc.time
    const c = ohlc.close
    if (x.length) {
      const y: number[] = []
      let cap = 100000
      for (let i=0;i<c.length;i++) {
        if (i===0) { y.push(cap); continue }
        const ret = c[i-1] ? (c[i]-c[i-1])/(c[i-1]) : 0
        cap = cap * (1+ret)
        y.push(cap)
      }
      setEq({ x, y })
    }
  }, [ohlc])
  useEffect(() => {
    let cancel = false
    async function pollDepth() {
      try {
        const res = await fetch(`${import.meta.env.VITE_API_BASE || 'http://localhost:8000'}/api/depth?symbol=RELIANCE&level=5`)
        if (!res.ok) return
        const json = await res.json()
        if (!cancel) setOb({ bids: json.bids || [], asks: json.asks || [] })
      } catch {}
    }
    pollDepth()
    const id = setInterval(pollDepth, 1500)
    return () => { cancel = true; clearInterval(id) }
  }, [])
  // Removed mock polling
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
        <div className="card p-3">
          <div className="flex items-center justify-between">
            <div>Connection</div>
            <div className={`w-2 h-2 rounded-full ${connected ? 'bg-green-500' : 'bg-red-500'}`} />
          </div>
          <div className="mt-2 flex gap-2">
            <button className="px-2 py-1 border border-white/10 rounded" onClick={() => setConnected(s => !s)}>{connected ? 'Disconnect' : 'Connect'}</button>
            <button className="px-2 py-1 border border-red-500 text-red-400 rounded">Kill Switch</button>
          </div>
        </div>
        <div className="card p-3">Margin • Buying Power</div>
        <div className="card p-3">Risk Caps</div>
        <div className="card p-3">Notifications</div>
      </div>
      <div className="grid grid-cols-12 gap-3">
        <section className="col-span-12 md:col-span-8 space-y-3">
          <div className="card p-3">
            <ChartHeader />
            <Suspense fallback={<Skeleton className="h-[360px] w-full" /> }>
              <Candles data={ohlc} />
            </Suspense>
          </div>
          <div className="card p-3">
            <div className="font-semibold mb-2">Equity</div>
            <Sparkline x={eq.x} y={eq.y} height={120} />
          </div>
        </section>
        <aside className="col-span-12 md:col-span-4 space-y-3">
          <OrderBook bids={ob.bids} asks={ob.asks} />
          <TradesDock trades={[]} />
          <OrderTicket />
        </aside>
      </div>
    </div>
  )
}
