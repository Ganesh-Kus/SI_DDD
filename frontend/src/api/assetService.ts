import { useCallback } from 'react'
import type { Candle } from '@/types/common-types'
import { generateOHLC } from '../lib/mockData'

// Minimal RTK-Query-like hook for vendor GraphsPage compatibility
export function useLazyGetAssetCandlesQuery(): [ (args: { id: number; tf: number; limit: number; offset: number }) => { unwrap: () => Promise<{ results: Candle[]; next?: string }> }, { isFetching: boolean } ] {
  const fn = useCallback((args: { id: number; tf: number; limit: number; offset: number }) => {
    const { time, open, high, low, close, volume } = generateOHLC(Math.max(300, args.limit))
    const results: Candle[] = time.map((t, i) => ({ timestamp: t, date: t, open: open[i], high: high[i], low: low[i], close: close[i], volume: volume[i] }))
    return {
      unwrap: async () => ({ results, next: undefined })
    }
  }, [])
  return [fn, { isFetching: false }]
}
