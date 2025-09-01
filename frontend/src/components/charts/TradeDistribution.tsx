import Plot from 'react-plotly.js'
import { tvDarkTemplate } from '../../lib/plotlyTemplate'
import type { Trade } from '../../types'

export default function TradeDistribution({ trades }: { trades: Trade[] }) {
  const returns = trades.map(t => (t.net ?? t.gross ?? 0))
  return (
    <div className="card p-2">
      <Plot
        data={[{ type: 'histogram', x: returns, marker: { color: 'var(--tv-accent)' }, nbinsx: 30 }]}
        layout={{ ...tvDarkTemplate.layout, height: 220, margin: { l: 40, r: 16, t: 10, b: 20 } }}
        config={tvDarkTemplate.config as any}
        useResizeHandler
        style={{ width: '100%' }}
      />
    </div>
  )
}

