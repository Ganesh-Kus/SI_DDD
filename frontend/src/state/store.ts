import { create } from 'zustand'

type ThemeMode = 'dark' | 'alt'

type AppState = {
  theme: ThemeMode
  symbol: string
  interval: string
  accentIndex: number
  chartTab: 'overview' | 'depth' | 'trades'
  setSymbol: (s: string) => void
  setInterval: (i: string) => void
  toggleAccent: () => void
  setChartTab: (t: 'overview' | 'depth' | 'trades') => void
  toggleTheme: () => void
  setTheme: (t: ThemeMode) => void
}

function applyThemeAttr(theme: ThemeMode) {
  const root = document.documentElement
  if (theme === 'alt') root.setAttribute('data-theme', 'alt')
  else root.removeAttribute('data-theme')
  try { localStorage.setItem('traderx-theme', theme) } catch {}
}

const initialTheme: ThemeMode = (() => {
  try {
    const saved = localStorage.getItem('traderx-theme') as ThemeMode | null
    return saved === 'alt' ? 'alt' : 'dark'
  } catch { return 'dark' }
})()

export const useAppStore = create<AppState>((set, get) => ({
  theme: initialTheme,
  symbol: 'RELIANCE',
  interval: '1m',
  accentIndex: 0,
  chartTab: 'overview',
  setSymbol: (symbol) => set({ symbol }),
  setInterval: (interval) => set({ interval }),
  toggleAccent: () => {
    const next = (get().accentIndex + 1) % 2
    const color = next === 0 ? '#00c8a8' : '#b388ff'
    document.documentElement.style.setProperty('--tv-accent', color)
    set({ accentIndex: next })
  },
  setChartTab: (chartTab) => set({ chartTab }),
  toggleTheme: () => {
    const next: ThemeMode = get().theme === 'dark' ? 'alt' : 'dark'
    applyThemeAttr(next)
    set({ theme: next })
  },
  setTheme: (t) => { applyThemeAttr(t); set({ theme: t }) }
}))
