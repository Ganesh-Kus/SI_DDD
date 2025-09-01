type Level = { price: number; size: number; }

type Props = {
  bids: Level[]
  asks: Level[]
  mid?: number
  maxSize?: number
}

export default function OrderBook({ bids, asks, mid, maxSize }: Props) {
  const max = maxSize || Math.max(...bids.map(b => b.size), ...asks.map(a => a.size), 1)
  return (
    <div className="card p-0 overflow-hidden">
      <div className="px-3 py-2 text-xs text-[var(--tv-muted)]" style={{ background: 'var(--tv-grad-1)' }}>Order Book</div>
      <div className="grid grid-cols-2 text-xs">
        <div className="border-r border-white/10">
          <div className="px-2 py-1 text-[var(--tv-muted)]">Bids</div>
          <div className="divide-y divide-white/5">
            {bids.map((l, i) => (
              <Row key={i} price={l.price} size={l.size} max={max} side="bid" />
            ))}
          </div>
        </div>
        <div>
          <div className="px-2 py-1 text-[var(--tv-muted)]">Asks</div>
          <div className="divide-y divide-white/5">
            {asks.map((l, i) => (
              <Row key={i} price={l.price} size={l.size} max={max} side="ask" />
            ))}
          </div>
        </div>
      </div>
      {mid && (
        <div className="px-3 py-1 border-t border-white/10 text-xs text-[var(--tv-muted)]">Mid: <span className="text-[var(--tv-text)]">{fmt(lim2(mid))}</span></div>
      )}
    </div>
  )
}

function Row({ price, size, max, side }: { price: number; size: number; max: number; side: 'bid'|'ask' }) {
  const pct = Math.max(0.06, Math.min(1, size / max))
  const bg = side === 'bid' ? 'var(--tv-up)' : 'var(--tv-down)'
  const grad = side === 'bid'
    ? `linear-gradient(90deg, ${withAlpha(bg,0.22)} ${pct*100}%, transparent 0)`
    : `linear-gradient(270deg, ${withAlpha(bg,0.22)} ${pct*100}%, transparent 0)`
  return (
    <div className="relative px-2 py-1">
      <div className="absolute inset-0 pointer-events-none" style={{ backgroundImage: grad }} />
      <div className="relative flex items-center justify-between">
        <span style={{ color: side==='bid' ? 'var(--tv-up)' : 'var(--tv-down)' }}>{fmt(lim2(price))}</span>
        <span className="text-[var(--tv-muted)]">{fmt(size)}</span>
      </div>
    </div>
  )
}

function withAlpha(hex: string, a: number) {
  // Accepts rgb/hex; for simplicity treat as hex-like fall-back color mix
  return hex.replace(')', `, ${a})`).replace('rgb(', 'rgba(')
}

function fmt(n: number) {
  if (n >= 1e6) return (n/1e6).toFixed(1) + 'M'
  if (n >= 1e3) return (n/1e3).toFixed(1) + 'k'
  return String(n)
}

function lim2(n: number) { return Math.round(n * 100) / 100 }

