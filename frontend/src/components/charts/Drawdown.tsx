import Plot from 'react-plotly.js'
import { useMemo } from 'react'
import { tvDarkTemplate } from '../../lib/plotlyTemplate'
import { useCrosshair } from '../../state/crosshair'

type Props = { x?: string[]; dd?: number[]; onSelectTime?: (iso: string) => void }

export default function Drawdown({ x = [], dd = [], onSelectTime }: Props) {
  const y = dd.map(v => -Math.abs(v))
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
          type: 'scatter', mode: 'lines', x, y,
          line: { color: 'var(--tv-down)' }, fill: 'tozeroy', name: 'Drawdown'
        }]}
        layout={{
          ...tvDarkTemplate.layout,
          height: 200,
          margin: { l: 40, r: 16, t: 10, b: 20 },
          yaxis: { ...tvDarkTemplate.layout.yaxis, range: [Math.min(-1, ...y), 0] },
          shapes
        }}
        config={tvDarkTemplate.config as any}
        onHover={(e: any) => {
          const v = (e.points?.[0]?.x ?? null) as string | null
          if (v && source !== 'drawdown') setHover(v, 'drawdown')
        }}
        onUnhover={() => { if (source === 'drawdown') setHover(null, null) }}
        onClick={(e: any) => { const iso = e?.points?.[0]?.x as string | undefined; if (iso && onSelectTime) onSelectTime(iso) }}
        useResizeHandler
        style={{ width: '100%' }}
      />
    </div>
  )
}
