import { useState, useEffect } from 'react'
import { Card } from '../components/ui/card'
import { Button } from '../components/ui/button'
import { Label } from '../components/ui/label'
import { Badge } from '../components/ui/badge'
import { Switch } from '../components/ui/switch'
import { 
  startLiveTrading, 
  stopLiveTrading, 
  getSummary, 
  getPositions, 
  placeOrder,
  searchInstruments,
  TraderXWebSocket,
  type LiveTradingRequest,
  type SummaryResponse,
  type Position,
  type OrderRequest,
  type Instrument
} from '../lib/api'

interface StrategyConfig {
  name: string
  symbol: string
  ema_fast_period: number
  ema_slow_period: number
  atr_period: number
  risk_per_trade: number
}

const STRATEGY_PRESETS = {
  'Conservative': { ema_fast_period: 12, ema_slow_period: 26, atr_period: 14, risk_per_trade: 1.0 },
  'Aggressive': { ema_fast_period: 5, ema_slow_period: 13, atr_period: 10, risk_per_trade: 3.0 },
  'Scalping': { ema_fast_period: 3, ema_slow_period: 8, atr_period: 5, risk_per_trade: 2.0 }
}

export default function LiveTrading() {
  const [isLiveActive, setIsLiveActive] = useState(false)
  const [isDryRun, setIsDryRun] = useState(true)
  const [summary, setSummary] = useState<SummaryResponse | null>(null)
  const [positions, setPositions] = useState<Position[]>([])
  const [instruments, setInstruments] = useState<Instrument[]>([])
  const [selectedSymbol, setSelectedSymbol] = useState('RELIANCE')
  const [selectedPreset, setSelectedPreset] = useState<keyof typeof STRATEGY_PRESETS>('Conservative')
  const [strategyConfig, setStrategyConfig] = useState<StrategyConfig>({
    name: 'EMA_ATR_Live',
    symbol: 'RELIANCE',
    ...STRATEGY_PRESETS.Conservative
  })
  const [connectionStatus, setConnectionStatus] = useState<'disconnected' | 'connecting' | 'connected'>('disconnected')

  useEffect(() => {
    loadData()
    const interval = setInterval(loadData, 5000)
    return () => clearInterval(interval)
  }, [])

  useEffect(() => {
    setStrategyConfig(prev => ({
      ...prev,
      name: `EMA_ATR_${selectedPreset}_Live`,
      symbol: selectedSymbol,
      ...STRATEGY_PRESETS[selectedPreset]
    }))
  }, [selectedPreset, selectedSymbol])

  const loadData = async () => {
    try {
      const [summaryRes, positionsRes, instrumentsRes] = await Promise.all([
        getSummary().catch(() => null),
        getPositions().catch(() => ({ positions: [] })),
        searchInstruments('', 50).catch(() => ({ items: [] }))
      ])

      if (summaryRes) setSummary(summaryRes)
      setPositions(positionsRes.positions)
      setInstruments(instrumentsRes.items)
    } catch (err) {
      console.error('Failed to load data:', err)
    }
  }

  const handleStartLiveTrading = async () => {
    try {
      const request: LiveTradingRequest = {
        strategy_type: 'EMA_ATR',
        strategy_config: strategyConfig,
        symbols: [selectedSymbol],
        dry_run: isDryRun
      }

      await startLiveTrading(request)
      setIsLiveActive(true)
    } catch (err) {
      alert('Failed to start live trading: ' + (err instanceof Error ? err.message : 'Unknown error'))
    }
  }

  const handleStopLiveTrading = async () => {
    try {
      await stopLiveTrading()
      setIsLiveActive(false)
    } catch (err) {
      alert('Failed to stop live trading: ' + (err instanceof Error ? err.message : 'Unknown error'))
    }
  }

  const formatCurrency = (amount: number) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      minimumFractionDigits: 0,
      maximumFractionDigits: 0
    }).format(amount)
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Live Trading</h1>
          <p className="text-muted-foreground">Real-time algorithmic trading</p>
        </div>
        <Badge variant={isLiveActive ? "destructive" : "outline"}>
          {isLiveActive ? "🔴 LIVE" : "⚪ INACTIVE"}
        </Badge>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-1 space-y-6">
          <Card className="p-4">
            <h3 className="font-semibold mb-3">Trading Mode</h3>
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <Label htmlFor="dry-run">Dry Run Mode</Label>
                <Switch
                  id="dry-run"
                  checked={isDryRun}
                  onCheckedChange={setIsDryRun}
                  disabled={isLiveActive}
                />
              </div>
              <p className="text-sm text-gray-600">
                {isDryRun 
                  ? "Orders will be simulated" 
                  : "⚠️ Real money trading!"
                }
              </p>
            </div>
          </Card>

          <Card className="p-4">
            <h3 className="font-semibold mb-3">Strategy</h3>
            <div className="space-y-3">
              <div>
                <Label>Symbol</Label>
                <select
                  value={selectedSymbol}
                  onChange={(e) => setSelectedSymbol(e.target.value)}
                  disabled={isLiveActive}
                  className="w-full px-3 py-2 border rounded-md"
                >
                  {instruments.map((instrument) => (
                    <option key={instrument.symbol} value={instrument.symbol}>
                      {instrument.symbol}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <Label>Preset</Label>
                <select
                  value={selectedPreset}
                  onChange={(e) => setSelectedPreset(e.target.value as keyof typeof STRATEGY_PRESETS)}
                  disabled={isLiveActive}
                  className="w-full px-3 py-2 border rounded-md"
                >
                  {Object.keys(STRATEGY_PRESETS).map((preset) => (
                    <option key={preset} value={preset}>{preset}</option>
                  ))}
                </select>
              </div>
            </div>
          </Card>

          <Card className="p-4">
            <h3 className="font-semibold mb-3">Controls</h3>
            {!isLiveActive ? (
              <Button
                onClick={handleStartLiveTrading}
                className="w-full bg-green-600 hover:bg-green-700"
              >
                Start Live Trading
              </Button>
            ) : (
              <Button
                onClick={handleStopLiveTrading}
                variant="destructive"
                className="w-full"
              >
                Stop Live Trading
              </Button>
            )}
          </Card>
        </div>

        <div className="lg:col-span-2 space-y-6">
          {summary && (
            <Card className="p-4">
              <h3 className="font-semibold mb-3">Portfolio</h3>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="text-center">
                  <div className={`text-2xl font-bold ${summary.net_pnl >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                    {formatCurrency(summary.net_pnl)}
                  </div>
                  <div className="text-sm text-gray-600">Net P&L</div>
                </div>
                <div className="text-center">
                  <div className="text-2xl font-bold">
                    {formatCurrency(summary.balance)}
                  </div>
                  <div className="text-sm text-gray-600">Balance</div>
                </div>
                <div className="text-center">
                  <div className="text-2xl font-bold">
                    {summary.positions}
                  </div>
                  <div className="text-sm text-gray-600">Positions</div>
                </div>
                <div className="text-center">
                  <div className="text-2xl font-bold">
                    {summary.orders}
                  </div>
                  <div className="text-sm text-gray-600">Orders</div>
                </div>
              </div>
            </Card>
          )}

          <Card className="p-4">
            <h3 className="font-semibold mb-3">Positions</h3>
            {positions.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b">
                      <th className="text-left p-2">Symbol</th>
                      <th className="text-right p-2">Qty</th>
                      <th className="text-right p-2">Avg Price</th>
                      <th className="text-right p-2">P&L</th>
                    </tr>
                  </thead>
                  <tbody>
                    {positions.map((position, index) => (
                      <tr key={index} className="border-b">
                        <td className="p-2 font-medium">{position.symbol}</td>
                        <td className="text-right p-2">{position.quantity}</td>
                        <td className="text-right p-2">₹{position.average_price.toFixed(2)}</td>
                        <td className={`text-right p-2 ${position.pnl >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                          ₹{position.pnl.toFixed(2)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="text-center py-8 text-gray-500">
                No open positions
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  )
}
