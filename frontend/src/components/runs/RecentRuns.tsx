import { useBacktestStore } from '../../state/backtestStore'

export default function RecentRuns() {
  const runs = useBacktestStore(s => s.runs)
  return (
    <div className="card p-0 overflow-hidden">
      <div className="px-3 py-2 text-xs text-[var(--tv-muted)]" style={{ background: 'var(--tv-grad-1)' }}>Recent Runs</div>
      <div className="p-2 text-sm divide-y divide-white/5">
        {runs.length === 0 && <div className="text-[var(--tv-muted)] p-2">No runs yet</div>}
        {runs.map(r => (
          <div key={r.id} className="flex items-center justify-between px-2 py-2">
            <div>
              <div className="font-medium">{r.id}</div>
              <div className="text-xs text-[var(--tv-muted)]">{new Date(r.startedAt).toLocaleString()} • {r.status}</div>
            </div>
            <div className="text-xs text-[var(--tv-muted)]">{Object.keys(r.params||{}).length} params</div>
          </div>
        ))}
      </div>
    </div>
  )
}

