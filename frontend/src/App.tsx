import { Routes, Route, Navigate } from 'react-router-dom'
import Sidebar from './components/common/Sidebar'
import Navbar from './components/common/Navbar'
import Topbar from './components/common/Topbar'
import TickerStrip from './components/common/TickerStrip'
import GlobalShortcuts from './components/common/GlobalShortcuts'
import Dashboard from './pages/Dashboard'
import BacktestStudio from './pages/BacktestStudio'
import Replay from './pages/Replay'
import Live from './pages/Live'
import LiveTrading from './pages/LiveTrading'
import ReplayTrading from './pages/ReplayTrading'
import StrategyLibrary from './pages/StrategyLibrary'
// Vendor graphs are present but not wired into routes by default

export default function App() {
  return (
    <div className="min-h-screen bg-[var(--tv-bg)] text-[var(--tv-text)]">
      <div className="flex">
        <Sidebar />
        <div className="flex-1 min-h-screen">
          <Navbar />
          <Topbar />
          <TickerStrip />
          <GlobalShortcuts />
          <main className="p-3 md:p-4">
            <Routes>
              <Route path="/" element={<Navigate to="/dashboard" replace />} />
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/backtest" element={<BacktestStudio />} />
              <Route path="/replay" element={<Replay />} />
              <Route path="/replay-trading" element={<ReplayTrading />} />
              <Route path="/live" element={<Live />} />
              <Route path="/live-trading" element={<LiveTrading />} />
              <Route path="/strategies" element={<StrategyLibrary />} />
              { /* vendor graphs disabled */ }
            </Routes>
          </main>
        </div>
      </div>
    </div>
  )
}
