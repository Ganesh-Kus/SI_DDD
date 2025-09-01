import { create } from 'zustand'

export type BacktestRun = {
  id: string
  params: Record<string, any>
  startedAt: number
  status: 'queued' | 'running' | 'completed' | 'failed'
}

type BacktestState = {
  runs: BacktestRun[]
  addRun: (r: BacktestRun) => void
  updateRun: (id: string, patch: Partial<BacktestRun>) => void
}

export const useBacktestStore = create<BacktestState>((set) => ({
  runs: [],
  addRun: (r) => set((s) => ({ runs: [r, ...s.runs] })),
  updateRun: (id, patch) => set((s) => ({
    runs: s.runs.map(r => r.id === id ? { ...r, ...patch } : r)
  }))
}))

