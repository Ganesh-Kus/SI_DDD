import Plot from 'react-plotly.js'
import { tvDarkTemplate } from '../../lib/plotlyTemplate'

function rolling(arr: number[], win: number) {
  const out: number[] = []
  for (let i = 0; i < arr.length; i++) {
    const a = Math.max(0, i - win + 1)
    const slice = arr.slice(a, i + 1)
    const mean = slice.reduce((s, v) => s + v, 0) / slice.length
    const std = Math.sqrt(slice.reduce((s, v) => s + (v - mean) ** 2, 0) / slice.length) || 1
    out.push(mean / std * Math.sqrt(252))
  }
  return out
}

export default function RollingSharpe({ times, returns, window = 30 }: { times: string[]; returns: number[]; window?: number }) {
  const rs = rolling(returns, window)
  return (
    <div className="card p-2">
      <Plot
        data={[{ type: 'scatter', mode: 'lines', x: times, y: rs, line: { color: 'var(--tv-accent)' } }]}
        layout={{ ...tvDarkTemplate.layout, height: 220, margin: { l: 40, r: 16, t: 10, b: 20 } }}
        config={tvDarkTemplate.config as any}
        useResizeHandler
        style={{ width: '100%' }}
      />
    </div>
  )
}

