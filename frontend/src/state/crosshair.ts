import { create } from 'zustand'

type CrosshairState = {
  hoverX: string | null
  source: string | null
  setHover: (x: string | null, source: string | null) => void
}

export const useCrosshair = create<CrosshairState>((set) => ({
  hoverX: null,
  source: null,
  setHover: (hoverX, source) => set({ hoverX, source })
}))

