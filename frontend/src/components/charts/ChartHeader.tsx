import { useAppStore } from '../../state/store'
import { BarChart2, Layers3, Rows2, Clock3 } from 'lucide-react'

const timeframes = ['1m', '5m', '15m', '1h', '1d']

export default function ChartHeader() {
  const chartTab = useAppStore(s => s.chartTab)
  const setChartTab = useAppStore(s => s.setChartTab)
  const interval = useAppStore(s => s.interval)
  const setInterval = useAppStore(s => s.setInterval)

  return (
    <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
      <div className="flex items-center gap-1">
        <TabButton active={chartTab==='overview'} onClick={() => setChartTab('overview')} icon={<BarChart2 size={16} />}>Overview</TabButton>
        <TabButton active={chartTab==='depth'} onClick={() => setChartTab('depth')} icon={<Layers3 size={16} />}>Depth</TabButton>
        <TabButton active={chartTab==='trades'} onClick={() => setChartTab('trades')} icon={<Rows2 size={16} />}>Trades</TabButton>
      </div>
      <div className="flex items-center gap-1">
        <span className="text-xs text-[var(--tv-muted)] flex items-center gap-1 mr-1"><Clock3 size={14} /> TF</span>
        {timeframes.map(tf => (
          <button
            key={tf}
            onClick={() => setInterval(tf)}
            className={`px-2 py-1 rounded border text-xs ${interval===tf ? 'border-[var(--tv-accent)] text-[var(--tv-accent)]' : 'border-white/10 text-[var(--tv-text)] hover:bg-white/5'}`}
          >{tf}</button>
        ))}
      </div>
    </div>
  )
}

function TabButton({ active, onClick, icon, children }: { active: boolean; onClick: () => void; icon: React.ReactNode; children: React.ReactNode }) {
  return (
    <button onClick={onClick} className={`px-2 py-1 rounded border text-xs inline-flex items-center gap-1 ${active ? 'border-[var(--tv-accent)] text-[var(--tv-accent)] bg-white/[0.02]' : 'border-white/10 hover:bg-white/5'}`}>
      {icon}{children}
    </button>
  )
}

