import { useState, useEffect } from 'react'
import { Card } from '../components/ui/card'
import { Button } from '../components/ui/button'
import { Label } from '../components/ui/label'
import { Badge } from '../components/ui/badge'
import { runReplay, searchInstruments, type ReplayRequest, type BacktestResponse, type Instrument } from '../lib/api'
import EquityCurve from '../components/charts/EquityCurve'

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

const TIMEFRAMES = [
  { value: '1T', label: '1 min' },
  { value: '3T', label: '3 min' },
  { value: '5T', label: '5 min' },
  { value: '15T', label: '15 min' }
]

export default function ReplayTrading() {
  const [instruments, setInstruments] = useState<Instrument[]>([])
  const [selectedSymbol, setSelectedSymbol] = useState('RELIANCE')
  const [selectedPreset, setSelectedPreset] = useState<keyof typeof STRATEGY_PRESETS>('Conservative')
  const [strategyConfig, setStrategyConfig] = useState<StrategyConfig>({
    name: 'EMA_ATR_Replay',
    symbol: 'RELIANCE',
    ...STRATEGY_PRESETS.Conservative
  })
  const [timeframe, setTimeframe] = useState('1T')
  const [replayDate, setReplayDate] = useState('2024-01-15')
  const [isRunning, setIsRunning] = useState(false)
  const [result, setResult] = useState<BacktestResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    loadInstruments()
  }, [])

  useEffect(() => {
    setStrategyConfig(prev => ({
      ...prev,
      name: `EMA_ATR_${selectedPreset}_Replay`,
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

  const handleRunReplay = async () => {
    setIsRunning(true)
    setError(null)
    setResult(null)

    try {
      const request: ReplayRequest = {
        strategy_type: 'EMA_ATR',
        strategy_config: strategyConfig,
        symbols: [selectedSymbol],
        replay_date: replayDate,
        timeframe
      }

      const response = await runReplay(request)
      setResult(response)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Replay failed')
    } finally {
      setIsRunning(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Replay Trading</h1>
          <p className="text-muted-foreground">Simulate trading on historical days with intrabar precision</p>
        </div>
        <Badge variant="outline">
          Historical Simulation
        </Badge>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-1 space-y-6">
          <Card className="p-4">
            <h3 className="font-semibold mb-3">Symbol Selection</h3>
            <div>
              <Label>Symbol</Label>
              <select
                value={selectedSymbol}
                onChange={(e) => setSelectedSymbol(e.target.value)}
                className="w-full px-3 py-2 border rounded-md"
              >
                {instruments.map((instrument) => (
                  <option key={instrument.symbol} value={instrument.symbol}>
                    {instrument.symbol}
                  </option>
                ))}
              </select>
            </div>
          </Card>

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
                  <Label>Fast EMA</Label>
                  <input
                    type="number"
                    value={strategyConfig.ema_fast_period}
                    onChange={(e) => setStrategyConfig(prev => ({ 
                      ...prev, 
                      ema_fast_period: parseInt(e.target.value) 
                    }))}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                </div>
                <div>
                  <Label>Slow EMA</Label>
                  <input
                    type="number"
                    value={strategyConfig.ema_slow_period}
                    onChange={(e) => setStrategyConfig(prev => ({ 
                      ...prev, 
                      ema_slow_period: parseInt(e.target.value) 
                    }))}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <Label>ATR Period</Label>
                  <input
                    type="number"
                    value={strategyConfig.atr_period}
                    onChange={(e) => setStrategyConfig(prev => ({ 
                      ...prev, 
                      atr_period: parseInt(e.target.value) 
                    }))}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                </div>
                <div>
                  <Label>Risk %</Label>
                  <input
                    type="number"
                    step="0.1"
                    value={strategyConfig.risk_per_trade}
                    onChange={(e) => setStrategyConfig(prev => ({ 
                      ...prev, 
                      risk_per_trade: parseFloat(e.target.value) 
                    }))}
                    className="w-full px-3 py-2 border rounded-md"
                  />
                </div>
              </div>
            </div>
          </Card>

          <Card className="p-4">
            <h3 className="font-semibold mb-3">Replay Parameters</h3>
            <div className="space-y-3">
              <div>
                <Label>Timeframe</Label>
                <select
                  value={timeframe}
                  onChange={(e) => setTimeframe(e.target.value)}
                  className="w-full px-3 py-2 border rounded-md"
                >
                  {TIMEFRAMES.map((tf) => (
                    <option key={tf.value} value={tf.value}>{tf.label}</option>
                  ))}
                </select>
              </div>

              <div>
                <Label>Replay Date</Label>
                <input
                  type="date"
                  value={replayDate}
                  onChange={(e) => setReplayDate(e.target.value)}
                  className="w-full px-3 py-2 border rounded-md"
                />
              </div>

              <Button
                onClick={handleRunReplay}
                disabled={isRunning}
                className="w-full"
              >
                {isRunning ? 'Running Replay...' : 'Run Replay'}
              </Button>
            </div>
          </Card>
        </div>

        <div className="lg:col-span-2 space-y-6">
          {error && (
            <Card className="p-4 border-red-200 bg-red-50">
              <h3 className="font-semibold text-red-800 mb-2">Error</h3>
              <p className="text-red-700">{error}</p>
            </Card>
          )}

          {result && (
            <>
              <Card className="p-4">
                <h3 className="font-semibold mb-3">Replay Results</h3>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  <div className="text-center">
                    <div className={`text-2xl font-bold ${result.return_percentage >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                      {result.return_percentage.toFixed(2)}%
                    </div>
                    <div className="text-sm text-gray-600">Return</div>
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
                    <div className="text-sm text-gray-600">Trades</div>
                  </div>
                  <div className="text-center">
                    <div className="text-2xl font-bold">
                      {result.win_rate.toFixed(1)}%
                    </div>
                    <div className="text-sm text-gray-600">Win Rate</div>
                  </div>
                </div>
              </Card>

              {result.equity_curve && result.equity_curve.length > 0 && (
                <Card className="p-4">
                  <h3 className="font-semibold mb-3">Equity Curve</h3>
                  <EquityCurve data={result.equity_curve} />
                </Card>
              )}

              <Card className="p-4">
                <h3 className="font-semibold mb-3">Replay Details</h3>
                <div className="grid grid-cols-2 gap-4 text-sm">
                  <div>
                    <span className="font-medium">Strategy:</span> {result.strategy_name}
                  </div>
                  <div>
                    <span className="font-medium">Date:</span> {replayDate}
                  </div>
                  <div>
                    <span className="font-medium">Timeframe:</span> {timeframe}
                  </div>
                  <div>
                    <span className="font-medium">Symbol:</span> {selectedSymbol}
                  </div>
                  <div>
                    <span className="font-medium">Start Time:</span> {new Date(result.start_time).toLocaleTimeString()}
                  </div>
                  <div>
                    <span className="font-medium">End Time:</span> {new Date(result.end_time).toLocaleTimeString()}
                  </div>
                </div>
              </Card>
            </>
          )}

          {!result && !error && !isRunning && (
            <Card className="p-8 text-center">
              <div className="text-gray-500">
                <div className="text-4xl mb-4">🔄</div>
                <h3 className="text-lg font-semibold mb-2">Ready for Replay</h3>
                <p>Select a date and strategy to replay historical trading</p>
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}
