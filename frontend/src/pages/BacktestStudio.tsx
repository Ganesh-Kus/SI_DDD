import { useState, useEffect } from 'react'
import { Card } from '../components/ui/card'
import { Button } from '../components/ui/button'
import { Label } from '../components/ui/label'
import { Badge } from '../components/ui/badge'
import { runBacktest, searchInstruments, type BacktestRequest, type BacktestResponse, type Instrument } from '../lib/api'
import EquityCurve from '../components/charts/EquityCurve'
import TradesTable from '../components/tables/TradesTable'

interface StrategyConfig {
  name: string
  symbol: string
  ema_fast_period: number
  ema_slow_period: number
  atr_period: number
  risk_per_trade: number
}

const STRATEGY_PRESETS = {
  'Conservative': {
    ema_fast_period: 12,
    ema_slow_period: 26,
    atr_period: 14,
    risk_per_trade: 1.0
  },
  'Aggressive': {
    ema_fast_period: 5,
    ema_slow_period: 13,
    atr_period: 10,
    risk_per_trade: 3.0
  },
  'Scalping': {
    ema_fast_period: 3,
    ema_slow_period: 8,
    atr_period: 5,
    risk_per_trade: 2.0
  },
  'Swing': {
    ema_fast_period: 21,
    ema_slow_period: 50,
    atr_period: 20,
    risk_per_trade: 1.5
  }
}

const TIMEFRAMES = [
  { value: '1T', label: '1 min' },
  { value: '3T', label: '3 min' },
  { value: '5T', label: '5 min' },
  { value: '15T', label: '15 min' },
  { value: '30T', label: '30 min' },
  { value: '1H', label: '1 hour' }
]

export default function BacktestStudio() {
  const [instruments, setInstruments] = useState<Instrument[]>([])
  const [selectedSymbol, setSelectedSymbol] = useState('RELIANCE')
  const [symbolSearch, setSymbolSearch] = useState('')
  const [selectedPreset, setSelectedPreset] = useState<keyof typeof STRATEGY_PRESETS>('Conservative')
  const [customConfig, setCustomConfig] = useState<StrategyConfig>({
    name: 'EMA_ATR_Conservative',
    symbol: 'RELIANCE',
    ...STRATEGY_PRESETS.Conservative
  })
  const [timeframe, setTimeframe] = useState('5T')
  const [startDate, setStartDate] = useState('2015-02-02')
  const [endDate, setEndDate] = useState('2015-02-03')
  const [initialCapital, setInitialCapital] = useState(100000)
  const [isRunning, setIsRunning] = useState(false)
  const [result, setResult] = useState<BacktestResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  // Load instruments on mount
  useEffect(() => {
    loadInstruments()
  }, [])

  // Update config when preset changes
  useEffect(() => {
    setCustomConfig(prev => ({
      ...prev,
      name: `EMA_ATR_${selectedPreset}`,
      symbol: selectedSymbol,
      ...STRATEGY_PRESETS[selectedPreset]
    }))
  }, [selectedPreset, selectedSymbol])

  const loadInstruments = async () => {
    try {
      const response = await searchInstruments('', 100)
      setInstruments(response.items)
    } catch (err) {
      console.error('Failed to load instruments:', err)
    }
  }

  const searchSymbols = async (query: string) => {
    if (!query) {
      loadInstruments()
      return
    }

    try {
      const response = await searchInstruments(query, 50)
      setInstruments(response.items)
    } catch (err) {
      console.error('Failed to search instruments:', err)
    }
  }

  const handleSymbolSearch = (query: string) => {
    setSymbolSearch(query)
    searchSymbols(query)
  }

  const handleRunBacktest = async () => {
    setIsRunning(true)
    setError(null)
    setResult(null)

    try {
      const request: BacktestRequest = {
        strategy_type: 'EMA_ATR',
        strategy_config: customConfig,
        symbols: [selectedSymbol],
        timeframe,
        start_date: `${startDate}T09:15:00`,
        end_date: `${endDate}T15:30:00`,
        initial_capital: initialCapital
      }

      const response = await runBacktest(request)
      console.log('Backtest response:', response)

      if (response.success) {
        setResult(response)
        setError(null)
      } else {
        setError(`Backtest failed: ${response.strategy_name || 'Unknown error'}`)
        setResult(null)
      }
    } catch (err) {
      console.error('Backtest error:', err)
      setError(err instanceof Error ? err.message : 'Backtest failed')
    } finally {
      setIsRunning(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Backtest Studio</h1>
          <p className="text-muted-foreground">Test your strategies with historical data</p>
        </div>
        <Badge variant="outline" className="text-xs">
          Powered by NautilusTrader
        </Badge>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Configuration Panel */}
        <div className="lg:col-span-1 space-y-6">
          {/* Symbol Selection */}
          <Card className="p-4">
            <h3 className="font-semibold mb-3">Symbol Selection</h3>
            <div className="space-y-3">
              <div>
                <Label htmlFor="symbol-search">Search Symbols</Label>
                <input
                  id="symbol-search"
                  type="text"
                  value={symbolSearch}
                  onChange={(e) => handleSymbolSearch(e.target.value)}
                  placeholder="Type to search..."
                  className="w-full px-3 py-2 border rounded-md"
                />
              </div>
              <div className="max-h-40 overflow-y-auto border rounded-md">
                {instruments.map((instrument) => (
                  <div
                    key={instrument.symbol}
                    onClick={() => setSelectedSymbol(instrument.symbol)}
                    className={`p-2 cursor-pointer hover:bg-gray-50 ${selectedSymbol === instrument.symbol ? 'bg-blue-50 border-l-4 border-blue-500' : ''
                      }`}
                  >
                    <div className="font-medium">{instrument.symbol}</div>
                    <div className="text-sm text-gray-500">{instrument.name}</div>
                  </div>
                ))}
              </div>
              <div className="text-sm text-gray-600">
                Selected: <span className="font-medium">{selectedSymbol}</span>
              </div>
            </div>
          </Card>

          {/* Strategy Configuration */}
          <Card className="p-4">
            <h3 className="font-semibold mb-3">Strategy Configuration</h3>
            <div className="space-y-3">
              <div>
                <Label>Strategy Preset</Label>
                <select
                  value={selectedPreset}
                  onChange={(e) => setSelectedPreset(e.target.value as keyof typeof STRATEGY_PRESETS)}
                  className="w-full px-3 py-2 border rounded-md"
                >
                  {Object.keys(STRATEGY_PRESETS).map((preset) => (
                    <option key={preset} value={preset}>{preset}</option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <Label htmlFor="fast-ema">Fast EMA</Label>
                  <input
                    id="fast-ema"
                    type="number"
                    value={customConfig.ema_fast_period}
                    onChange={(e) => setCustomConfig(prev => ({ ...prev, ema_fast_period: parseInt(e.target.value) }))}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                </div>
                <div>
                  <Label htmlFor="slow-ema">Slow EMA</Label>
                  <input
                    id="slow-ema"
                    type="number"
                    value={customConfig.ema_slow_period}
                    onChange={(e) => setCustomConfig(prev => ({ ...prev, ema_slow_period: parseInt(e.target.value) }))}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <Label htmlFor="atr-period">ATR Period</Label>
                  <input
                    id="atr-period"
                    type="number"
                    value={customConfig.atr_period}
                    onChange={(e) => setCustomConfig(prev => ({ ...prev, atr_period: parseInt(e.target.value) }))}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                </div>
                <div>
                  <Label htmlFor="risk-per-trade">Risk %</Label>
                  <input
                    id="risk-per-trade"
                    type="number"
                    step="0.1"
                    value={customConfig.risk_per_trade}
                    onChange={(e) => setCustomConfig(prev => ({ ...prev, risk_per_trade: parseFloat(e.target.value) }))}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                </div>
              </div>
            </div>
          </Card>

          {/* Backtest Parameters */}
          <Card className="p-4">
            <h3 className="font-semibold mb-3">Backtest Parameters</h3>
            <div className="space-y-3">
              <div>
                <Label htmlFor="timeframe">Timeframe</Label>
                <select
                  id="timeframe"
                  value={timeframe}
                  onChange={(e) => setTimeframe(e.target.value)}
                  className="w-full px-3 py-2 border rounded-md"
                >
                  {TIMEFRAMES.map((tf) => (
                    <option key={tf.value} value={tf.value}>{tf.label}</option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <Label htmlFor="start-date">Start Date</Label>
                  <input
                    id="start-date"
                    type="date"
                    value={startDate}
                    onChange={(e) => setStartDate(e.target.value)}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                </div>
                <div>
                  <Label htmlFor="end-date">End Date</Label>
                  <input
                    id="end-date"
                    type="date"
                    value={endDate}
                    onChange={(e) => setEndDate(e.target.value)}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                </div>
              </div>

              <div>
                <Label htmlFor="initial-capital">Initial Capital (₹)</Label>
                <input
                  id="initial-capital"
                  type="number"
                  value={initialCapital}
                  onChange={(e) => setInitialCapital(parseInt(e.target.value))}
                  className="w-full px-3 py-2 border rounded-md"
                />
              </div>

              <Button
                onClick={handleRunBacktest}
                disabled={isRunning}
                className="w-full"
              >
                {isRunning ? 'Running Backtest...' : 'Run Backtest'}
              </Button>
            </div>
          </Card>
        </div>

        {/* Results Panel */}
        <div className="lg:col-span-2 space-y-6">
          {error && (
            <Card className="p-4 border-red-200 bg-red-50">
              <h3 className="font-semibold text-red-800 mb-2">Error</h3>
              <p className="text-red-700">{error}</p>
            </Card>
          )}

          {isRunning && (
            <Card className="p-4 border-blue-200 bg-blue-50">
              <h3 className="font-semibold text-blue-800 mb-2">Running Backtest...</h3>
              <p className="text-blue-700">Please wait while we process your strategy.</p>
            </Card>
          )}

          {!isRunning && !result && !error && (
            <Card className="p-4 border-gray-200 bg-gray-50">
              <h3 className="font-semibold text-gray-800 mb-2">Ready to Backtest</h3>
              <p className="text-gray-700">Configure your strategy parameters and click "Run Backtest" to see results.</p>
            </Card>
          )}

          {result && (
            <>
              {/* Performance Summary */}
              <Card className="p-4">
                <h3 className="font-semibold mb-3">Performance Summary</h3>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  <div className="text-center">
                    <div className="text-2xl font-bold text-green-600">
                      {result.return_percentage.toFixed(2)}%
                    </div>
                    <div className="text-sm text-gray-600">Total Return</div>
                  </div>
                  <div className="text-center">
                    <div className="text-2xl font-bold">
                      ₹{result.total_pnl.toLocaleString()}
                    </div>
                    <div className="text-sm text-gray-600">P&L</div>
                  </div>
                  <div className="text-center">
                    <div className="text-2xl font-bold">
                      {result.total_trades}
                    </div>
                    <div className="text-sm text-gray-600">Total Trades</div>
                  </div>
                  <div className="text-center">
                    <div className="text-2xl font-bold">
                      {result.win_rate.toFixed(1)}%
                    </div>
                    <div className="text-sm text-gray-600">Win Rate</div>
                  </div>
                </div>
              </Card>

              {/* Equity Curve */}
              {result.equity_curve && result.equity_curve.length > 0 && (
                <Card className="p-4">
                  <h3 className="font-semibold mb-3">Equity Curve</h3>
                  <EquityCurve data={result.equity_curve} />
                </Card>
              )}

              {/* Trades Table */}
              {result.trades && result.trades.length > 0 && (
                <Card className="p-4">
                  <h3 className="font-semibold mb-3">Trade History</h3>
                  <TradesTable trades={result.trades.map(trade => ({
                    id: trade.id,
                    entryTime: trade.entry_time,
                    exitTime: trade.exit_time,
                    side: trade.side.toLowerCase() as 'long' | 'short',
                    qty: trade.quantity,
                    entry: trade.entry_price,
                    exit: trade.exit_price,
                    gross: trade.pnl,
                    net: trade.pnl
                  }))} />
                </Card>
              )}

              {/* Strategy Details */}
              <Card className="p-4">
                <h3 className="font-semibold mb-3">Strategy Details</h3>
                <div className="grid grid-cols-2 gap-4 text-sm">
                  <div>
                    <span className="font-medium">Strategy:</span> {result.strategy_name}
                  </div>
                  <div>
                    <span className="font-medium">Mode:</span> {result.mode}
                  </div>
                  <div>
                    <span className="font-medium">Start Time:</span> {new Date(result.start_time).toLocaleString()}
                  </div>
                  <div>
                    <span className="font-medium">End Time:</span> {new Date(result.end_time).toLocaleString()}
                  </div>
                  <div>
                    <span className="font-medium">Initial Balance:</span> ₹{result.initial_balance.toLocaleString()}
                  </div>
                  <div>
                    <span className="font-medium">Final Balance:</span> ₹{result.final_balance.toLocaleString()}
                  </div>
                  <div>
                    <span className="font-medium">Max Drawdown:</span> {result.max_drawdown.toFixed(2)}%
                  </div>
                </div>
              </Card>
            </>
          )}

          {!result && !error && !isRunning && (
            <Card className="p-8 text-center">
              <div className="text-gray-500">
                <div className="text-4xl mb-4">📊</div>
                <h3 className="text-lg font-semibold mb-2">Ready to Backtest</h3>
                <p>Configure your strategy and click "Run Backtest" to see results</p>
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}