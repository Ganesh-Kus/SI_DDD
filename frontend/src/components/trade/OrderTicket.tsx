import { useState } from 'react'
import { placeOrder } from '../../lib/api'
import { useAppStore } from '../../state/store'

export default function OrderTicket() {
  const [side, setSide] = useState<'buy'|'sell'>('buy')
  const [qty, setQty] = useState(1)
  const [type, setType] = useState<'market'|'limit'>('market')
  const [price, setPrice] = useState<number | ''>('')
  const [sl, setSl] = useState('')
  const [tp, setTp] = useState('')
  const symbol = useAppStore(s => s.symbol)
  const [placing, setPlacing] = useState(false)
  const [message, setMessage] = useState<string | null>(null)

  async function submit(orderSide: 'buy' | 'sell') {
    try {
      setPlacing(true); setMessage(null)
      const resp = await placeOrder({
        symbol: symbol,
        side: orderSide === 'buy' ? 'BUY' : 'SELL',
        quantity: qty,
        order_type: type.toUpperCase() as 'MARKET' | 'LIMIT' | 'STOP',
        price: type === 'limit' ? Number(price || 0) : undefined,
        trigger_price: sl ? Number(sl) : undefined,
        dry_run: true,
      })
      setMessage(`${resp.status}: ${resp.order_id}`)
    } catch (e: any) {
      setMessage(`Error: ${e?.message || 'failed'}`)
    } finally {
      setPlacing(false)
    }
  }

  return (
    <div className="card p-0 overflow-hidden">
      <div className="px-3 py-2 text-xs text-[var(--tv-muted)]" style={{ background: 'var(--tv-grad-1)' }}>Order Ticket</div>
      <div className="p-3 text-sm space-y-2">
        <div className="flex gap-2">
          <button onClick={() => setSide('buy')} className={`flex-1 px-2 py-1 rounded border ${side==='buy' ? 'border-[var(--tv-up)] text-[var(--tv-up)]' : 'border-white/10 hover:bg-white/5'}`}>Buy</button>
          <button onClick={() => setSide('sell')} className={`flex-1 px-2 py-1 rounded border ${side==='sell' ? 'border-[var(--tv-down)] text-[var(--tv-down)]' : 'border-white/10 hover:bg-white/5'}`}>Sell</button>
        </div>
        <div className="flex gap-2 items-center">
          <label className="w-20 text-[var(--tv-muted)]">Qty</label>
          <input className="flex-1 bg-transparent border border-white/10 rounded px-2 py-1" type="number" value={qty} onChange={e => setQty(Math.max(1, Number(e.target.value||1)))} />
        </div>
        <div className="flex gap-2 items-center">
          <span className="w-20" />
          {[1,5,10,25,50,100].map(n => (
            <button key={n} onClick={() => setQty(n)} className="px-2 py-1 text-xs rounded border border-white/10 hover:bg-white/5">{n}</button>
          ))}
        </div>
        <div className="flex gap-2 items-center">
          <label className="w-20 text-[var(--tv-muted)]">Type</label>
          <select className="flex-1 bg-transparent border border-white/10 rounded px-2 py-1" value={type} onChange={e => setType(e.target.value as any)}>
            <option value="market">Market</option>
            <option value="limit">Limit</option>
          </select>
        </div>
        {type==='limit' && (
          <div className="flex gap-2 items-center">
            <label className="w-20 text-[var(--tv-muted)]">Limit</label>
            <input className="flex-1 bg-transparent border border-white/10 rounded px-2 py-1" value={price} onChange={e => setPrice(Number(e.target.value)||'')} placeholder="Price" />
          </div>
        )}
        <div className="flex gap-2 items-center">
          <label className="w-20 text-[var(--tv-muted)]">SL/TP</label>
          <input className="flex-1 bg-transparent border border-white/10 rounded px-2 py-1" value={sl} onChange={e => setSl(e.target.value)} placeholder="SL %" />
          <input className="flex-1 bg-transparent border border-white/10 rounded px-2 py-1" value={tp} onChange={e => setTp(e.target.value)} placeholder="TP %" />
        </div>
        <div className="flex gap-2">
          <button disabled={placing} onClick={()=>submit('buy')} className="flex-1 px-3 py-2 rounded border" style={{ borderColor: 'var(--tv-up)', color: 'var(--tv-up)' }}>
            {side==='buy' ? 'Buy' : 'Short'} {qty}
          </button>
          <button disabled={placing} onClick={()=>submit('sell')} className="flex-1 px-3 py-2 rounded border" style={{ borderColor: 'var(--tv-down)', color: 'var(--tv-down)' }}>
            {side==='sell' ? 'Sell' : 'Cover'} {qty}
          </button>
        </div>
        {message && <div className="text-xs text-[var(--tv-muted)] mt-2">{message}</div>}
      </div>
    </div>
  )
}
