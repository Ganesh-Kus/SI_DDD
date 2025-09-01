export type Trade = {
  id: string
  entryTime: string
  exitTime?: string
  side: 'long' | 'short'
  qty: number
  entry: number
  exit?: number
  sl?: number
  tp?: number
  gross?: number
  net?: number
  tags?: string[]
}

