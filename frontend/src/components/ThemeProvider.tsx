import React, { createContext, useContext } from 'react'

const ThemeCtx = createContext({ theme: 'dark' as 'dark'|'light' })
export function ThemeProvider({ children }: { children: React.ReactNode }) {
  return <ThemeCtx.Provider value={{ theme: 'dark' }}>{children}</ThemeCtx.Provider>
}
export function useTheme() { return useContext(ThemeCtx) }

