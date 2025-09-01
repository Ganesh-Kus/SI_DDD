import Plot from 'react-plotly.js'
import { tvDarkTemplate } from '../../lib/plotlyTemplate'

type Props = { times: string[]; returns: number[]; onCellClick?: (dayIndex: number, hour: number) => void }

export default function PnLHeatmap({ times, returns, onCellClick }: Props) {
  const days = ['Mon','Tue','Wed','Thu','Fri','Sat','Sun']
  const hours = Array.from({ length: 24 }, (_, i) => i)
  const grid: number[][] = Array.from({ length: days.length }, () => Array(hours.length).fill(0))
  for (let i = 0; i < times.length; i++) {
    const d = new Date(times[i])
    const day = (d.getDay() + 6) % 7 // Mon=0
    const hour = d.getHours()
    grid[day][hour] += returns[i] || 0
  }
  return (
    <div className="card p-2">
      <Plot
        data={[{ type: 'heatmap', z: grid, x: hours, y: days, colorscale: [['0','rgb(239,83,80)'],['0.5','rgb(19,26,35)'],['1','rgb(38,166,154)']], colorbar: { outlinecolor: 'rgba(0,0,0,0)' } }]}
        layout={{ ...tvDarkTemplate.layout, height: 220, margin: { l: 40, r: 16, t: 10, b: 20 } }}
        config={tvDarkTemplate.config as any}
        onClick={(e: any) => {
          const pt = e?.points?.[0]
          if (!pt) return
          const hour = pt.x as number
          const dayLabel = pt.y as string
          const dayIndex = days.indexOf(dayLabel)
          if (dayIndex >= 0 && onCellClick) onCellClick(dayIndex, hour)
        }}
        useResizeHandler
        style={{ width: '100%' }}
      />
    </div>
  )
}
