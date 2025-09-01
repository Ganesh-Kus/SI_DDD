import Plot from 'react-plotly.js'
import { useMemo } from 'react'
import { tvDarkTemplate } from '../../lib/plotlyTemplate'
import { useCrosshair } from '../../state/crosshair'

type Props = { 
  x?: string[]; 
  y?: number[];
  data?: { time: string; equity: number }[];
}

export default function EquityCurve({ x = [], y = [], data }: Props) {
  // If data is provided, extract x and y from it
  const xData = data ? data.map(d => d.time) : x;
  const yData = data ? data.map(d => d.equity) : y;
  const { hoverX, setHover, source } = useCrosshair()
  const shapes = useMemo(() => (
    hoverX ? [{
      type: 'line' as const,
      x0: hoverX, x1: hoverX,
      yref: 'paper', y0: 0, y1: 1,
      line: { color: 'var(--tv-muted)', width: 1, dash: 'dot' as const }
    }] : []
  ), [hoverX])

  return (
    <div className="card p-2">
      <Plot
        data={[{
          type: 'scatter', mode: 'lines', x: xData, y: yData,
          line: { color: 'var(--tv-accent)' },
          fill: 'tozeroy', name: 'Equity'
        }]}
        layout={{
          ...tvDarkTemplate.layout,
          height: 200,
          margin: { l: 40, r: 16, t: 10, b: 20 },
          shapes
        }}
        config={tvDarkTemplate.config as any}
        onHover={(e: any) => {
          const v = (e.points?.[0]?.x ?? null) as string | null
          if (v && source !== 'equity') setHover(v, 'equity')
        }}
        onUnhover={() => { if (source === 'equity') setHover(null, null) }}
        useResizeHandler
        style={{ width: '100%' }}
      />
    </div>
  )
}
