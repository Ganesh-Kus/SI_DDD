export default function StrategyLibrary() {
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <div key={i} className="card p-3">
            <div className="font-semibold">Strategy {i + 1}</div>
            <div className="text-sm text-[var(--tv-muted)]">Tags • Version • Author</div>
            <div className="mt-2 flex gap-2">
              <button className="px-2 py-1 border border-white/10 rounded">Load</button>
              <button className="px-2 py-1 border border-white/10 rounded">Edit Params</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

