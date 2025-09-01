import type { Trade } from '../../types'

type Props = { trades: Trade[]; onSelect?: (t: Trade) => void; selectedId?: string | null }

export default function TradesTable({ trades, onSelect, selectedId }: Props) {
  return (
    <div className="overflow-auto max-h-[420px] text-sm">
      <table className="w-full text-left border-collapse">
        <thead className="sticky top-0 bg-[var(--tv-surface)]">
          <tr className="border-b border-white/10">
            {['id','in','out','side','qty','entry','exit','gross','net'].map(h => (
              <th key={h} className="px-2 py-1 font-medium text-[var(--tv-muted)]">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {trades.map(t => (
            <tr
              key={t.id}
              onClick={() => onSelect?.(t)}
              className={`border-b border-white/5 hover:bg-white/5 cursor-pointer ${selectedId===t.id?'bg-white/10':''}`}
            >
              <td className="px-2 py-1">{t.id}</td>
              <td className="px-2 py-1">{shortTs(t.entryTime)}</td>
              <td className="px-2 py-1">{t.exitTime ? shortTs(t.exitTime) : '-'}</td>
              <td className="px-2 py-1">{t.side}</td>
              <td className="px-2 py-1">{t.qty}</td>
              <td className="px-2 py-1">{fmtN(t.entry)}</td>
              <td className="px-2 py-1">{t.exit ? fmtN(t.exit) : '-'}</td>
              <td className="px-2 py-1">{fmtN(t.gross ?? 0)}</td>
              <td className="px-2 py-1">{fmtN(t.net ?? 0)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function shortTs(iso: string) {
  try { return new Date(iso).toLocaleString() } catch { return iso }
}
function fmtN(n: number) {
  return Math.abs(n) >= 1000 ? n.toFixed(0) : n.toFixed(2)
}
