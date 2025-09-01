# TraderX Frontend

Modern React-based frontend for the TraderX algorithmic trading system.

## Features

- **📊 Dashboard**: Real-time portfolio overview and market data
- **🔬 Backtest Studio**: Historical strategy testing with NautilusTrader integration
- **🔄 Replay Trading**: Intraday simulation with tick-level precision
- **🔴 Live Trading**: Real-time algorithmic trading with Dhan broker integration
- **📈 Advanced Charts**: Interactive price charts, equity curves, and performance metrics
- **⚡ Real-time Updates**: WebSocket integration for live data feeds
- **🎯 Strategy Management**: Pre-configured EMA+ATR strategies (Conservative, Aggressive, Scalping, Swing)

## Technology Stack

- **React 18** with TypeScript
- **Vite** for fast development and building
- **TailwindCSS** for styling
- **React Router** for navigation
- **Plotly.js** for interactive charts
- **Zustand** for state management
- **WebSocket** for real-time communication

## Quick Start

### Prerequisites

- Node.js 18+ 
- npm or yarn
- TraderX API server running on port 8000

### Installation

```bash
# Install dependencies
npm install

# Start development server
npm run dev

# Build for production
npm run build

# Preview production build
npm run preview
```

### Environment Configuration

Create a `.env` file in the frontend directory:

```env
VITE_API_BASE=http://localhost:8000
```

## Project Structure

```
frontend/
├── src/
│   ├── components/          # Reusable UI components
│   │   ├── charts/         # Chart components (Plotly, TradingView)
│   │   ├── common/         # Common UI elements
│   │   ├── tables/         # Data tables
│   │   ├── trade/          # Trading-specific components
│   │   └── ui/             # Base UI components
│   ├── hooks/              # Custom React hooks
│   ├── lib/                # Utilities and API client
│   ├── pages/              # Page components
│   ├── state/              # State management
│   ├── styles/             # CSS and styling
│   └── types/              # TypeScript type definitions
├── public/                 # Static assets
└── dist/                   # Production build output
```

## Key Components

### Pages

- **Dashboard**: Portfolio overview and market summary
- **BacktestStudio**: Historical strategy testing interface
- **LiveTrading**: Real-time trading control panel
- **ReplayTrading**: Historical day replay simulation
- **StrategyLibrary**: Strategy management and configuration

### API Integration

The frontend communicates with the TraderX API through:

- **REST APIs**: For data fetching and trading operations
- **WebSocket**: For real-time updates and live trading feeds
- **Type Safety**: Full TypeScript integration with API contracts

### Chart Components

- **Candles**: OHLCV candlestick charts
- **EquityCurve**: Portfolio performance visualization
- **Sparkline**: Compact trend indicators
- **TradeDistribution**: Trade analysis charts

## Development

### Available Scripts

```bash
# Development
npm run dev              # Start dev server with hot reload
npm run build            # Build for production
npm run preview          # Preview production build
npm run lint             # Run ESLint

# Type checking
npx tsc --noEmit        # Check TypeScript types
```

### Code Style

- **TypeScript**: Strict mode enabled
- **ESLint**: Configured for React and TypeScript
- **Prettier**: Code formatting (if configured)
- **Component Structure**: Functional components with hooks

### Adding New Features

1. **Create Component**: Add to appropriate directory in `src/components/`
2. **Add Types**: Define TypeScript interfaces in `src/types/`
3. **API Integration**: Update `src/lib/api.ts` for new endpoints
4. **State Management**: Use Zustand stores in `src/state/`
5. **Routing**: Add routes in `src/App.tsx`

## API Integration

### REST Endpoints

```typescript
// Market Data
getInstruments()         // Get available symbols
getOHLCV()              // Get price data
getSummary()            // Get portfolio summary

// Trading
runBacktest()           // Execute backtest
runReplay()             // Run replay simulation
startLiveTrading()      // Start live trading
stopLiveTrading()       // Stop live trading
placeOrder()            // Place manual order
getPositions()          // Get current positions
getOrders()             // Get order history
```

### WebSocket Events

```typescript
// Real-time Updates
{
  type: 'live_update',
  timestamp: '2024-01-15T10:30:00Z',
  status: 'active',
  strategy: 'EMA_ATR_Conservative'
}

// Market Data
{
  type: 'market_data',
  symbol: 'RELIANCE',
  price: 2450.75,
  change: +15.25
}
```

## Strategy Configuration

### Predefined Strategies

```typescript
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
```

## Deployment

### Production Build

```bash
# Build optimized production bundle
npm run build

# Serve with static file server
npx serve -s dist -l 3000
```

### Docker Deployment

```dockerfile
FROM node:18-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --only=production
COPY . .
RUN npm run build
EXPOSE 3000
CMD ["npx", "serve", "-s", "dist", "-l", "3000"]
```

### Environment Variables

```env
# API Configuration
VITE_API_BASE=http://localhost:8000

# Feature Flags
VITE_ENABLE_LIVE_TRADING=true
VITE_ENABLE_PAPER_TRADING=true

# Chart Configuration
VITE_CHART_THEME=dark
VITE_DEFAULT_TIMEFRAME=5T
```

## Performance Optimization

- **Code Splitting**: Lazy loading of chart components
- **Memoization**: React.memo for expensive components
- **Virtual Scrolling**: For large data tables
- **WebSocket Throttling**: Prevents UI flooding
- **Chart Optimization**: Efficient data structures for Plotly

## Security Considerations

- **API Authentication**: JWT tokens (when implemented)
- **CORS Configuration**: Proper origin restrictions
- **Input Validation**: Client-side validation for all forms
- **Secure WebSocket**: WSS in production
- **Environment Variables**: No secrets in client code

## Troubleshooting

### Common Issues

1. **API Connection Failed**
   - Check if TraderX API is running on port 8000
   - Verify VITE_API_BASE environment variable
   - Check CORS configuration

2. **Charts Not Loading**
   - Ensure Plotly.js is properly installed
   - Check browser console for JavaScript errors
   - Verify chart data format

3. **WebSocket Connection Issues**
   - Check WebSocket URL configuration
   - Verify firewall settings
   - Check browser WebSocket support

### Debug Mode

```bash
# Enable debug logging
VITE_DEBUG=true npm run dev

# Check API connectivity
curl http://localhost:8000/api/health
```

## Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature/new-feature`
3. Commit changes: `git commit -am 'Add new feature'`
4. Push to branch: `git push origin feature/new-feature`
5. Submit pull request

## License

This project is part of the TraderX algorithmic trading system.