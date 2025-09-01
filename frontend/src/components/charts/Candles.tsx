import Plot from 'react-plotly.js'
import { useMemo } from 'react'
import { tvDarkTemplate } from '../../lib/plotlyTemplate'
import { useCrosshair } from '../../state/crosshair'
import type { Trade } from '../../types'

type Props = {
  data?: {
    time: string[]
    open: number[]
    high: number[]
    low: number[]
    close: number[]
    volume?: number[]
  }
  selectedTrade?: Trade
  xRange?: [string, string] | null
}

export default function Candles({ data, selectedTrade, xRange }: Props) {
  const t = data?.time ?? []
  const o = data?.open ?? []
  const h = data?.high ?? []
  const l = data?.low ?? []
  const c = data?.close ?? []

  const { hoverX, setHover, source } = useCrosshair()
  const shapes = useMemo(() => (
    hoverX ? [{
      type: 'line' as const,
      x0: hoverX, x1: hoverX,
      yref: 'paper', y0: 0, y1: 1,
      line: { color: 'var(--tv-muted)', width: 1, dash: 'dot' as const }
    }] : []
  ), [hoverX])

  const tradeMarkers = useMemo(() => {
    if (!selectedTrade) return [] as any[]
    const entryIdx = t.indexOf(selectedTrade.entryTime)
    const exitIdx = selectedTrade.exitTime ? t.indexOf(selectedTrade.exitTime) : -1
    const traces: any[] = []
    if (entryIdx >= 0) {
      traces.push({
        type: 'scatter', mode: 'markers', x: [t[entryIdx]], y: [selectedTrade.entry],
        marker: { color: 'var(--tv-up)', symbol: 'triangle-up', size: 10 }, name: 'Entry', hoverinfo: 'x+y+name'
      })
    }
    if (exitIdx >= 0 && selectedTrade.exit != null) {
      traces.push({
        type: 'scatter', mode: 'markers', x: [t[exitIdx]], y: [selectedTrade.exit],
        marker: { color: 'var(--tv-down)', symbol: 'triangle-down', size: 10 }, name: 'Exit', hoverinfo: 'x+y+name'
      })
    }
    return traces
  }, [selectedTrade, t])

  const tradeShapes = useMemo(() => {
    if (!selectedTrade) return [] as any[]
    const shapes: any[] = []
    if (selectedTrade.entryTime) {
      shapes.push({ type: 'line', x0: selectedTrade.entryTime, x1: selectedTrade.entryTime, yref: 'paper', y0: 0, y1: 1, line: { color: 'var(--tv-up)', width: 1, dash: 'dot' } })
    }
    if (selectedTrade.exitTime) {
      shapes.push({ type: 'line', x0: selectedTrade.exitTime, x1: selectedTrade.exitTime, yref: 'paper', y0: 0, y1: 1, line: { color: 'var(--tv-down)', width: 1, dash: 'dot' } })
    }
    return shapes
  }, [selectedTrade])

  return (
    <div className="card p-2">
      <Plot
        data={[{
          type: 'candlestick',
          x: t, open: o, high: h, low: l, close: c,
          increasing: { line: { color: 'var(--tv-up)' } },
          decreasing: { line: { color: 'var(--tv-down)' } },
          name: 'Price'
        }, ...tradeMarkers]}
        layout={{
          ...tvDarkTemplate.layout,
          height: 360,
          margin: { l: 40, r: 16, t: 10, b: 20 },
          xaxis: { ...tvDarkTemplate.layout.xaxis, rangeslider: { visible: false }, range: xRange ?? undefined },
          shapes: [...shapes, ...tradeShapes]
        }}
        config={{ ...(tvDarkTemplate.config as any), scrollZoom: true }}
        uirevision={'candles'}
        onHover={(e: any) => {
          const x = (e.points?.[0]?.x ?? null) as string | null
          if (x && source !== 'candles') setHover(x, 'candles')
        }}
        onUnhover={() => {
          if (source === 'candles') setHover(null, null)
        }}
        useResizeHandler
        style={{ width: '100%' }}
      />
    </div>
  )
}
