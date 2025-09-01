import type { Trade } from '../types'

export function generateTimes(n = 300, stepMinutes = 1, end = new Date()): string[] {
  const times: string[] = []
  const ms = stepMinutes * 60 * 1000
  let t = end.getTime() - (n - 1) * ms
  for (let i = 0; i < n; i++) {
    times.push(new Date(t).toISOString())
    t += ms
  }
  return times
}

export function generateOHLC(n = 300) {
  const time = generateTimes(n)
  const open: number[] = []
  const high: number[] = []
  const low: number[] = []
  const close: number[] = []
  let price = 100
  for (let i = 0; i < n; i++) {
    const drift = (Math.sin(i / 20) + Math.random() - 0.5) * 0.5
    const o = price
    const c = Math.max(1, o + drift)
    const h = Math.max(o, c) + Math.random()
    const l = Math.min(o, c) - Math.random()
    open.push(o)
    close.push(c)
    high.push(h)
    low.push(l)
    price = c
  }
  const volume = Array.from({ length: n }, () => Math.floor(100 + Math.random() * 400))
  return { time, open, high, low, close, volume }
}

export function generateEquity(n = 300, base = 100000) {
  const x = generateTimes(n)
  const y: number[] = []
  let eq = base
  for (let i = 0; i < n; i++) {
    const pnl = (Math.sin(i / 10) + (Math.random() - 0.5)) * 50
    eq += pnl
    y.push(eq)
  }
  return { x, y }
}

export function equityToDrawdown(equity: number[]) {
  let peak = -Infinity
  const dd: number[] = []
  for (const e of equity) {
    peak = Math.max(peak, e)
    dd.push((e - peak) / peak)
  }
  return dd
}

export function generateTrades(times: string[], close: number[], every = 20): Trade[] {
  const out: Trade[] = []
  for (let i = every; i < times.length - every; i += every) {
    const entryIdx = i
    const exitIdx = i + Math.floor(every / 2)
    const side = Math.random() > 0.5 ? 'long' as const : 'short' as const
    const entry = close[entryIdx]
    const exit = close[exitIdx]
    const qty = 1
    const gross = side === 'long' ? (exit - entry) * qty : (entry - exit) * qty
    out.push({
      id: `T${i}`,
      entryTime: times[entryIdx],
      exitTime: times[exitIdx],
      side,
      qty,
      entry,
      exit,
      gross,
      net: gross * 0.999,
      tags: [gross >= 0 ? 'win' : 'loss']
    })
  }
  return out
}

export function mockKPIs() {
  return {
    netPnL: (Math.random() - 0.5) * 1000,
    openRisk: Math.random() * 5000,
    positions: Math.floor(Math.random() * 5),
    orders: Math.floor(Math.random() * 10),
  }
}

export function mockWatchlist(symbols = ['RELIANCE', 'TCS', 'INFY', 'HDFCBANK']) {
  return symbols.map(sym => {
    const x = generateTimes(120, 5)
    const y: number[] = []
    let p = 100 + Math.random() * 50
    for (let i = 0; i < x.length; i++) {
      p = Math.max(1, p + (Math.random() - 0.5) * 2)
      y.push(Number(p.toFixed(2)))
    }
    return { symbol: sym, x, y, last: y[y.length - 1], change: ((y[y.length - 1] - y[0]) / y[0]) * 100 }
  })
}

export type OBLevels = { bids: { price: number; size: number }[]; asks: { price: number; size: number }[]; mid: number }

export function generateOrderBook(mid = 100, levels = 12): OBLevels {
  const tick = 0.05
  const bids = [] as { price: number; size: number }[]
  const asks = [] as { price: number; size: number }[]
  for (let i = levels; i >= 1; i--) {
    const price = round2(mid - i * tick)
    bids.push({ price, size: Math.floor(50 + Math.random() * 500) })
  }
  for (let i = 1; i <= levels; i++) {
    const price = round2(mid + i * tick)
    asks.push({ price, size: Math.floor(50 + Math.random() * 500) })
  }
  return { bids: bids.reverse(), asks, mid }
}

function round2(n: number) { return Math.round(n * 100) / 100 }
