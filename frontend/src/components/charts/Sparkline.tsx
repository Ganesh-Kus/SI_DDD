import Plot from 'react-plotly.js'
import { tvDarkTemplate } from '../../lib/plotlyTemplate'

type Props = { x: string[]; y: number[]; color?: string; height?: number }

export default function Sparkline({ x, y, color = 'var(--tv-accent)', height = 80 }: Props) {
  return (
    <Plot
      data={[{ type: 'scatter', mode: 'lines', x, y, line: { color, width: 1.5 }, hoverinfo: 'skip' }]}
      layout={{
        ...tvDarkTemplate.layout,
        height,
        margin: { l: 8, r: 8, t: 2, b: 2 },
        xaxis: { visible: false },
        yaxis: { visible: false },
        showlegend: false,
      }}
      config={{ displayModeBar: false, responsive: true }}
      style={{ width: '100%' }}
      useResizeHandler
    />
  )
}

