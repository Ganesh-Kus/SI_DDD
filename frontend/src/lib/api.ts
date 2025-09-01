const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000'

// ==================== TYPES ====================

export interface HealthResponse {
  status: string
  timestamp: string
  version: string
  components: Record<string, string>
}

export interface Instrument {
  symbol: string
  exchange: string
  name: string
  lot_size: number
  tick_size: number
}

export interface OHLCV {
  time: string[]
  open: number[]
  high: number[]
  low: number[]
  close: number[]
  volume: number[]
}

export interface BacktestRequest {
  strategy_type: string
  strategy_config: Record<string, any>
  symbols: string[]
  timeframe: string
  start_date: string
  end_date: string
  initial_capital: number
}

export interface BacktestResponse {
  success: boolean
  strategy_name: string
  mode: string
  start_time: string
  end_time: string
  initial_balance: number
  final_balance: number
  total_pnl: number
  return_percentage: number
  total_trades: number
  win_rate: number
  max_drawdown: number
  equity_curve: Array<{ time: string; equity: number }>
  trades: Array<{
    id: string
    entry_time: string
    exit_time?: string
    side: string
    quantity: number
    entry_price: number
    exit_price?: number
    pnl?: number
  }>
  metrics: Record<string, any>
}

export interface ReplayRequest {
  strategy_type: string
  strategy_config: Record<string, any>
  symbols: string[]
  replay_date: string
  timeframe: string
}

export interface LiveTradingRequest {
  strategy_type: string
  strategy_config: Record<string, any>
  symbols: string[]
  dry_run: boolean
}

export interface OrderRequest {
  symbol: string
  side: 'BUY' | 'SELL'
  quantity: number
  order_type: 'MARKET' | 'LIMIT' | 'STOP'
  price?: number
  trigger_price?: number
  dry_run: boolean
}

export interface OrderResponse {
  order_id: string
  status: string
  message: string
}

export interface Position {
  symbol: string
  quantity: number
  average_price: number
  current_price: number
  pnl: number
  pnl_percentage: number
}

export interface SummaryResponse {
  net_pnl: number
  open_risk: number
  positions: number
  orders: number
  balance: number
  equity: number
  margin_used: number
  margin_available: number
}

// ==================== API FUNCTIONS ====================

export async function getHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE}/api/health`)
  if (!res.ok) throw new Error('Health check failed')
  return res.json()
}

export async function getSummary(): Promise<SummaryResponse> {
  const res = await fetch(`${API_BASE}/api/summary`)
  if (!res.ok) throw new Error('Failed to fetch summary')
  return res.json()
}

export async function getInstruments(symbol?: string): Promise<{ items: Instrument[] }> {
  const url = new URL(`${API_BASE}/api/instruments`)
  if (symbol) url.searchParams.set('symbol', symbol)
  const res = await fetch(url)
  if (!res.ok) throw new Error('Failed to fetch instruments')
  return res.json()
}

export async function searchInstruments(query: string, limit = 50): Promise<{ items: Instrument[] }> {
  const url = new URL(`${API_BASE}/api/instruments`)
  if (query) url.searchParams.set('query', query)
  url.searchParams.set('limit', String(limit))
  const res = await fetch(url)
  if (!res.ok) throw new Error('Failed to search instruments')
  return res.json()
}

export async function getOHLCV(params: {
  symbol: string
  timeframe?: string
  start?: string
  end?: string
}): Promise<OHLCV> {
  const res = await fetch(`${API_BASE}/api/ohlcv`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params)
  })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

export async function runBacktest(req: BacktestRequest): Promise<BacktestResponse> {
  const res = await fetch(`${API_BASE}/api/backtest`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req)
  })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

export async function runReplay(req: ReplayRequest): Promise<BacktestResponse> {
  const res = await fetch(`${API_BASE}/api/replay`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req)
  })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

export async function startLiveTrading(req: LiveTradingRequest): Promise<{ status: string; message: string }> {
  const res = await fetch(`${API_BASE}/api/live/start`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req)
  })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

export async function stopLiveTrading(): Promise<{ status: string; message: string }> {
  const res = await fetch(`${API_BASE}/api/live/stop`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' }
  })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

export async function placeOrder(req: OrderRequest): Promise<OrderResponse> {
  const res = await fetch(`${API_BASE}/api/orders/place`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req)
  })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

export async function getPositions(): Promise<{ positions: Position[] }> {
  const res = await fetch(`${API_BASE}/api/positions`)
  if (!res.ok) throw new Error('Failed to fetch positions')
  return res.json()
}

export async function getOrders(): Promise<{ orders: any[] }> {
  const res = await fetch(`${API_BASE}/api/orders`)
  if (!res.ok) throw new Error('Failed to fetch orders')
  return res.json()
}

// ==================== WEBSOCKET ====================

export class TraderXWebSocket {
  private ws: WebSocket | null = null
  private reconnectAttempts = 0
  private maxReconnectAttempts = 5
  private reconnectDelay = 1000

  constructor(
    private onMessage: (data: any) => void,
    private onError?: (error: Event) => void,
    private onConnect?: () => void,
    private onDisconnect?: () => void
  ) { }

  connect() {
    try {
      const wsUrl = API_BASE.replace('http', 'ws') + '/ws'
      this.ws = new WebSocket(wsUrl)

      this.ws.onopen = () => {
        console.log('✅ WebSocket connected')
        this.reconnectAttempts = 0
        this.onConnect?.()
      }

      this.ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data)
          this.onMessage(data)
        } catch (e) {
          console.error('Failed to parse WebSocket message:', e)
        }
      }

      this.ws.onclose = () => {
        console.log('🔌 WebSocket disconnected')
        this.onDisconnect?.()
        this.attemptReconnect()
      }

      this.ws.onerror = (error) => {
        console.error('❌ WebSocket error:', error)
        this.onError?.(error)
      }
    } catch (error) {
      console.error('Failed to connect WebSocket:', error)
      this.onError?.(error as Event)
    }
  }

  private attemptReconnect() {
    if (this.reconnectAttempts < this.maxReconnectAttempts) {
      this.reconnectAttempts++
      console.log(`🔄 Attempting to reconnect WebSocket (${this.reconnectAttempts}/${this.maxReconnectAttempts})`)

      setTimeout(() => {
        this.connect()
      }, this.reconnectDelay * this.reconnectAttempts)
    } else {
      console.error('❌ Max WebSocket reconnection attempts reached')
    }
  }

  disconnect() {
    if (this.ws) {
      this.ws.close()
      this.ws = null
    }
  }

  send(data: any) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data))
    } else {
      console.warn('WebSocket not connected, cannot send message')
    }
  }
}

// Legacy compatibility
export type PlaceOrderRequest = OrderRequest
export type PlaceOrderResponse = OrderResponse
export const postBacktest = runBacktest