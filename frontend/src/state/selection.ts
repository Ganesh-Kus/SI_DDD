import { create } from 'zustand'

type SelectionState = {
  selectedTradeId: string | null
  setSelectedTradeId: (id: string | null) => void
}

export const useSelection = create<SelectionState>((set) => ({
  selectedTradeId: null,
  setSelectedTradeId: (selectedTradeId) => set({ selectedTradeId })
}))

