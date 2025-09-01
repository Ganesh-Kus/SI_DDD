import { useEffect, useState } from 'react'
import { getOHLCV, type OHLCV } from '../lib/api'

export function useOHLCV(symbol: string, timeframe = '1T') {
  const [data, setData] = useState<OHLCV | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let ignore = false
    async function run() {
      try {
        setLoading(true)
        setError(null)
        const res = await getOHLCV({ symbol, timeframe })
        if (!ignore) setData(res)
      } catch (e: any) {
        if (!ignore) setError(e?.message ?? 'Failed to load OHLCV')
      } finally {
        if (!ignore) setLoading(false)
      }
    }
    if (symbol) run()
    return () => { ignore = true }
  }, [symbol, timeframe])

  return { data, loading, error }
}

