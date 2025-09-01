#!/usr/bin/env python3
"""
TraderX FastAPI Backend
======================

This FastAPI backend provides REST APIs for the TraderX trading system,
integrating with the unified NautilusTrader engine for consistent results
across backtesting, replay, and live trading modes.

Features:
- Market data APIs (OHLCV, instruments, real-time ticks)
- Trading APIs (orders, positions, portfolio)
- Strategy APIs (backtesting, replay, live trading)
- Dashboard APIs (summary, performance metrics)
- WebSocket APIs (real-time updates)
"""

import asyncio
import logging
import os
import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
import uvicorn
from contextlib import asynccontextmanager

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import pandas as pd

# Import TraderX components
from traderx.engines import EngineFactory, UnifiedNautilusEngine
from traderx.engines.config.nautilus_config import NautilusConfig
from traderx.market.duckdb_adapter.hybrid_adapter import HybridMarketDataAdapter
from traderx.market.dhan_adapter.dhan_broker_adapter import DhanBrokerAdapter
from traderx.strategy.ema_atr.strategy import EMAATRStrategy
from traderx.strategy.ema_atr.config import EMAATRConfig
from traderx.infra.events import InMemoryEventBus

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global state
app_state = {
    "market_adapter": None,
    "broker_adapter": None,
    "event_bus": None,
    "engine": None,
    "websocket_connections": set(),
    "live_trading_active": False,
    "current_strategy": None
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    logger.info("🚀 Starting TraderX API Server...")
    
    # Initialize adapters
    try:
        # Market data adapter - use paths relative to project root
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        default_db_path = os.path.join(project_root, 'data', 'duckdb', 'bars.duckdb')
        db_path = os.environ.get('DUCKDB_PATH', default_db_path)
        if not os.path.isabs(db_path):
            db_path = os.path.join(project_root, db_path)
        parquet_root = os.environ.get('PARQUET_ROOT', '/Users/ganeshkusundal/parquet_data')
        app_state["market_adapter"] = HybridMarketDataAdapter(db_path, parquet_root)
        
        # Event bus
        app_state["event_bus"] = InMemoryEventBus()
        
        # Broker adapter
        app_state["broker_adapter"] = DhanBrokerAdapter(app_state["event_bus"])
        
        # Unified engine
        app_state["engine"] = EngineFactory.create_engine(
            market_data_adapter=app_state["market_adapter"],
            broker_adapter=app_state["broker_adapter"],
            event_bus=app_state["event_bus"]
        )
        
        logger.info("✅ TraderX API Server initialized successfully")
        
    except Exception as e:
        logger.error(f"❌ Failed to initialize TraderX API: {e}")
        raise
    
    yield
    
    # Cleanup
    logger.info("🛑 Shutting down TraderX API Server...")
    if app_state["market_adapter"]:
        try:
            await app_state["market_adapter"].close()
        except:
            pass


# Create FastAPI app
app = FastAPI(
    title="TraderX API",
    description="REST API for TraderX algorithmic trading system",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================== PYDANTIC MODELS ====================

class HealthResponse(BaseModel):
    status: str
    timestamp: datetime
    version: str
    components: Dict[str, str]


class InstrumentResponse(BaseModel):
    symbol: str
    exchange: str
    name: str
    lot_size: int
    tick_size: float


class OHLCVRequest(BaseModel):
    symbol: str
    timeframe: str = "5T"
    start: Optional[str] = None
    end: Optional[str] = None


class OHLCVResponse(BaseModel):
    time: List[str]
    open: List[float]
    high: List[float]
    low: List[float]
    close: List[float]
    volume: List[int]


class BacktestRequest(BaseModel):
    strategy_type: str = "EMA_ATR"
    strategy_config: Dict[str, Any]
    symbols: List[str]
    timeframe: str = "5T"
    start_date: str
    end_date: str
    initial_capital: float = 100000.0


class BacktestResponse(BaseModel):
    success: bool
    strategy_name: str
    mode: str
    start_time: datetime
    end_time: datetime
    initial_balance: float
    final_balance: float
    total_pnl: float
    return_percentage: float
    total_trades: int
    win_rate: float
    max_drawdown: float
    equity_curve: List[Dict[str, Any]]
    trades: List[Dict[str, Any]]
    metrics: Dict[str, Any]


class ReplayRequest(BaseModel):
    strategy_type: str = "EMA_ATR"
    strategy_config: Dict[str, Any]
    symbols: List[str]
    replay_date: str
    timeframe: str = "1T"


class LiveTradingRequest(BaseModel):
    strategy_type: str = "EMA_ATR"
    strategy_config: Dict[str, Any]
    symbols: List[str]
    dry_run: bool = True


class OrderRequest(BaseModel):
    symbol: str
    side: str  # "BUY" or "SELL"
    quantity: int
    order_type: str = "MARKET"  # "MARKET", "LIMIT", "STOP"
    price: Optional[float] = None
    trigger_price: Optional[float] = None
    dry_run: bool = True


class OrderResponse(BaseModel):
    order_id: str
    status: str
    message: str


class PositionResponse(BaseModel):
    symbol: str
    quantity: int
    average_price: float
    current_price: float
    pnl: float
    pnl_percentage: float


class SummaryResponse(BaseModel):
    net_pnl: float
    open_risk: float
    positions: int
    orders: int
    balance: float
    equity: float
    margin_used: float
    margin_available: float


# ==================== HEALTH & STATUS ENDPOINTS ====================

@app.get("/api/health", response_model=HealthResponse)
async def get_health():
    """Get API health status."""
    try:
        # Test components
        components = {
            "market_adapter": "✅ Connected" if app_state["market_adapter"] else "❌ Disconnected",
            "broker_adapter": "✅ Connected" if app_state["broker_adapter"] else "❌ Disconnected",
            "engine": "✅ Ready" if app_state["engine"] else "❌ Not Ready",
            "live_trading": "🔴 Active" if app_state["live_trading_active"] else "⚪ Inactive"
        }
        
        return HealthResponse(
            status="healthy",
            timestamp=datetime.now(),
            version="1.0.0",
            components=components
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Health check failed: {str(e)}")


@app.get("/api/summary", response_model=SummaryResponse)
async def get_summary():
    """Get trading summary and portfolio overview."""
    try:
        if not app_state["broker_adapter"]:
            raise HTTPException(status_code=503, detail="Broker adapter not available")
        
        # Get broker data
        balance = await app_state["broker_adapter"].get_balance()
        positions = await app_state["broker_adapter"].get_positions()
        orders = await app_state["broker_adapter"].get_orders()
        
        # Calculate summary metrics
        net_pnl = sum(pos.get('pnl', 0) for pos in positions)
        open_risk = sum(abs(pos.get('quantity', 0)) * pos.get('price', 0) for pos in positions)
        
        return SummaryResponse(
            net_pnl=net_pnl,
            open_risk=open_risk,
            positions=len(positions),
            orders=len(orders),
            balance=float(balance.amount) if hasattr(balance, 'amount') else float(balance),
            equity=float(balance.amount) if hasattr(balance, 'amount') else float(balance),
            margin_used=0,  # Will need to get this from broker if available
            margin_available=float(balance.amount) if hasattr(balance, 'amount') else float(balance)
        )
        
    except Exception as e:
        logger.error(f"❌ Failed to get summary: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== MARKET DATA ENDPOINTS ====================

@app.get("/api/instruments")
async def get_instruments(symbol: Optional[str] = None, query: Optional[str] = None, limit: int = 50):
    """Get available instruments."""
    try:
        if not app_state["market_adapter"]:
            raise HTTPException(status_code=503, detail="Market adapter not available")
        
        # Get symbols from market adapter
        symbols = await app_state["market_adapter"].get_available_symbols()
        
        # Filter by query if provided
        if query:
            symbols = [s for s in symbols if query.upper() in s.upper()]
        
        # Filter by specific symbol if provided
        if symbol:
            symbols = [s for s in symbols if s == symbol.upper()]
        
        # Limit results
        symbols = symbols[:limit]
        
        # Convert to instrument format
        instruments = []
        for sym in symbols:
            instruments.append({
                "symbol": sym,
                "exchange": "NSE",
                "name": sym,
                "lot_size": 1,
                "tick_size": 0.05
            })
        
        return {"items": instruments}
        
    except Exception as e:
        logger.error(f"❌ Failed to get instruments: {e}")
        error_msg = str(e)
        if "not available" in error_msg.lower():
            raise HTTPException(status_code=503, detail="Market adapter not available")
        else:
            raise HTTPException(status_code=500, detail=error_msg)


@app.post("/api/ohlcv", response_model=OHLCVResponse)
async def get_ohlcv(request: OHLCVRequest):
    """Get OHLCV data for a symbol."""
    try:
        if not app_state["market_adapter"]:
            raise HTTPException(status_code=503, detail="Market adapter not available")
        
        # Parse dates
        start_date = datetime.fromisoformat(request.start) if request.start else datetime.now() - timedelta(days=7)
        end_date = datetime.fromisoformat(request.end) if request.end else datetime.now()
        
        # Fetch data
        data = await app_state["market_adapter"].fetch_ohlcv(
            symbol=request.symbol,
            timeframe=request.timeframe,
            start=start_date,
            end=end_date
        )
        
        if data is None or (hasattr(data, 'empty') and data.empty) or len(data) == 0:
            raise HTTPException(status_code=404, detail=f"No data found for {request.symbol}")
        
        # Convert to API format
        return OHLCVResponse(
            time=[str(ts) for ts in data.index],
            open=data['open'].tolist(),
            high=data['high'].tolist(),
            low=data['low'].tolist(),
            close=data['close'].tolist(),
            volume=data['volume'].tolist()
        )
        
    except Exception as e:
        logger.error(f"❌ Failed to get OHLCV data: {e}")
        error_msg = str(e)
        if "no data found" in error_msg.lower():
            raise HTTPException(status_code=404, detail=f"No data found for {request.symbol}")
        elif "not available" in error_msg.lower():
            raise HTTPException(status_code=503, detail="Market adapter not available")
        else:
            raise HTTPException(status_code=500, detail=error_msg)


# ==================== STRATEGY & BACKTESTING ENDPOINTS ====================

@app.post("/api/backtest", response_model=BacktestResponse)
async def run_backtest(request: BacktestRequest):
    """Run a backtest with specified strategy and parameters."""
    try:
        if not app_state["engine"]:
            raise HTTPException(status_code=503, detail="Trading engine not available")
        
        # Create strategy configuration
        if request.strategy_type == "EMA_ATR":
            # Extract config without name/symbol to avoid conflicts
            config_dict = request.strategy_config.copy()
            config_dict["name"] = config_dict.get("name", "EMA_ATR_Backtest")
            config_dict["symbol"] = request.symbols[0]  # Use first symbol
            
            config = EMAATRConfig(**config_dict)
            strategy = EMAATRStrategy(config)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported strategy type: {request.strategy_type}")
        
        # Parse dates
        start_date = datetime.fromisoformat(request.start_date)
        end_date = datetime.fromisoformat(request.end_date)
        
        # Run backtest
        result = await app_state["engine"].run_backtest(
            strategy=strategy,
            symbols=request.symbols,
            start_date=start_date,
            end_date=end_date,
            initial_balance=request.initial_capital
        )
        
        # Convert to API format
        return BacktestResponse(
            success=True,
            strategy_name=result.strategy_name,
            mode=result.mode,
            start_time=result.start_time,
            end_time=result.end_time,
            initial_balance=result.initial_balance,
            final_balance=result.final_balance,
            total_pnl=result.total_pnl,
            return_percentage=result.return_percentage,
            total_trades=len(result.trades),
            win_rate=result.metrics.get('win_rate', 0.0),
            max_drawdown=result.metrics.get('max_drawdown', 0.0),
            equity_curve=[],  # TODO: Extract from result
            trades=[],  # TODO: Convert trades to API format
            metrics=result.metrics
        )
        
    except HTTPException:
        # Re-raise HTTP exceptions with their original status codes
        raise
    except Exception as e:
        logger.error(f"❌ Backtest failed: {e}")
        # Check if it's a specific error type that should return different status codes
        error_msg = str(e)
        if "not available" in error_msg.lower():
            raise HTTPException(status_code=503, detail=error_msg)
        elif "unsupported" in error_msg.lower() or "invalid" in error_msg.lower():
            raise HTTPException(status_code=400, detail=error_msg)
        else:
            raise HTTPException(status_code=500, detail=error_msg)


@app.post("/api/replay", response_model=BacktestResponse)
async def run_replay(request: ReplayRequest):
    """Run a replay simulation for a specific date."""
    try:
        if not app_state["engine"]:
            raise HTTPException(status_code=503, detail="Trading engine not available")
        
        # Create strategy configuration
        if request.strategy_type == "EMA_ATR":
            # Extract config without name/symbol to avoid conflicts
            config_dict = request.strategy_config.copy()
            config_dict["name"] = config_dict.get("name", "EMA_ATR_Replay")
            config_dict["symbol"] = request.symbols[0]  # Use first symbol
            
            config = EMAATRConfig(**config_dict)
            strategy = EMAATRStrategy(config)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported strategy type: {request.strategy_type}")
        
        # Parse replay date
        replay_date = datetime.fromisoformat(request.replay_date)
        
        # Run replay
        result = await app_state["engine"].run_replay(
            strategy=strategy,
            symbols=request.symbols,
            replay_date=replay_date
        )
        
        # Convert to API format (similar to backtest)
        return BacktestResponse(
            success=True,
            strategy_name=result.strategy_name,
            mode=result.mode,
            start_time=result.start_time,
            end_time=result.end_time,
            initial_balance=result.initial_balance,
            final_balance=result.final_balance,
            total_pnl=result.total_pnl,
            return_percentage=result.return_percentage,
            total_trades=len(result.trades),
            win_rate=result.metrics.get('win_rate', 0.0),
            max_drawdown=result.metrics.get('max_drawdown', 0.0),
            equity_curve=[],
            trades=[],
            metrics=result.metrics
        )
        
    except HTTPException:
        # Re-raise HTTP exceptions with their original status codes
        raise
    except Exception as e:
        logger.error(f"❌ Replay failed: {e}")
        # Check if it's a specific error type that should return different status codes
        error_msg = str(e)
        if "not available" in error_msg.lower():
            raise HTTPException(status_code=503, detail=error_msg)
        elif "unsupported" in error_msg.lower() or "invalid" in error_msg.lower():
            raise HTTPException(status_code=400, detail=error_msg)
        else:
            raise HTTPException(status_code=500, detail=error_msg)


@app.post("/api/live/start")
async def start_live_trading(request: LiveTradingRequest):
    """Start live trading with specified strategy."""
    try:
        if not app_state["engine"]:
            raise HTTPException(status_code=503, detail="Trading engine not available")
        
        if app_state["live_trading_active"]:
            raise HTTPException(status_code=400, detail="Live trading already active")
        
        # Create strategy configuration
        if request.strategy_type == "EMA_ATR":
            config = EMAATRConfig(
                name=request.strategy_config.get("name", "EMA_ATR_Live"),
                symbol=request.symbols[0],
                **request.strategy_config
            )
            strategy = EMAATRStrategy(config)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported strategy type: {request.strategy_type}")
        
        # Store current strategy
        app_state["current_strategy"] = strategy
        app_state["live_trading_active"] = True
        
        # Start live trading in background
        asyncio.create_task(
            app_state["engine"].run_live(
                strategy=strategy,
                symbols=request.symbols
            )
        )
        
        return {"status": "started", "message": "Live trading started successfully"}
        
    except Exception as e:
        logger.error(f"❌ Failed to start live trading: {e}")
        app_state["live_trading_active"] = False
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/live/stop")
async def stop_live_trading():
    """Stop live trading."""
    try:
        if not app_state["live_trading_active"]:
            raise HTTPException(status_code=400, detail="Live trading not active")
        
        # Stop live trading
        if app_state["engine"]:
            await app_state["engine"].square_off_all()
        
        app_state["live_trading_active"] = False
        app_state["current_strategy"] = None
        
        return {"status": "stopped", "message": "Live trading stopped successfully"}
        
    except Exception as e:
        logger.error(f"❌ Failed to stop live trading: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== TRADING ENDPOINTS ====================

@app.post("/api/orders/place", response_model=OrderResponse)
async def place_order(request: OrderRequest):
    """Place a trading order."""
    try:
        if not app_state["broker_adapter"]:
            raise HTTPException(status_code=503, detail="Broker adapter not available")
        
        # Create order
        order_data = {
            "symbol": request.symbol,
            "side": request.side,
            "quantity": request.quantity,
            "order_type": request.order_type,
            "price": request.price,
            "trigger_price": request.trigger_price
        }
        
        if request.dry_run:
            # Simulate order placement
            order_id = f"DRY_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            return OrderResponse(
                order_id=order_id,
                status="SIMULATED",
                message="Order simulated successfully (dry run mode)"
            )
        else:
            # Place actual order
            result = await app_state["broker_adapter"].place_order(order_data)
            return OrderResponse(
                order_id=result.get("order_id", ""),
                status=result.get("status", "UNKNOWN"),
                message="Order placed successfully"
            )
        
    except Exception as e:
        logger.error(f"❌ Failed to place order: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/positions")
async def get_positions():
    """Get current positions."""
    try:
        if not app_state["broker_adapter"]:
            raise HTTPException(status_code=503, detail="Broker adapter not available")
        
        positions = await app_state["broker_adapter"].get_positions()
        
        # Convert to API format
        formatted_positions = []
        for pos in positions:
            formatted_positions.append({
                "symbol": pos.get("symbol", ""),
                "quantity": pos.get("quantity", 0),
                "average_price": pos.get("average_price", 0.0),
                "current_price": pos.get("current_price", 0.0),
                "pnl": pos.get("pnl", 0.0),
                "pnl_percentage": pos.get("pnl_percentage", 0.0)
            })
        
        return {"positions": formatted_positions}
        
    except Exception as e:
        logger.error(f"❌ Failed to get positions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/orders")
async def get_orders():
    """Get current orders."""
    try:
        if not app_state["broker_adapter"]:
            raise HTTPException(status_code=503, detail="Broker adapter not available")
        
        orders = await app_state["broker_adapter"].get_orders()
        return {"orders": orders}
        
    except Exception as e:
        logger.error(f"❌ Failed to get orders: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== WEBSOCKET ENDPOINTS ====================

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates."""
    await websocket.accept()
    app_state["websocket_connections"].add(websocket)
    
    try:
        while True:
            # Send periodic updates
            if app_state["live_trading_active"]:
                # Send live trading updates
                update = {
                    "type": "live_update",
                    "timestamp": datetime.now().isoformat(),
                    "status": "active",
                    "strategy": app_state["current_strategy"].name if app_state["current_strategy"] else None
                }
                await websocket.send_json(update)
            
            # Wait before next update
            await asyncio.sleep(1)
            
    except WebSocketDisconnect:
        app_state["websocket_connections"].discard(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        app_state["websocket_connections"].discard(websocket)


async def broadcast_to_websockets(message: dict):
    """Broadcast message to all connected WebSocket clients."""
    if app_state["websocket_connections"]:
        disconnected = set()
        for websocket in app_state["websocket_connections"]:
            try:
                await websocket.send_json(message)
            except:
                disconnected.add(websocket)
        
        # Remove disconnected clients
        app_state["websocket_connections"] -= disconnected


# ==================== MAIN ====================

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    host = os.environ.get("HOST", "0.0.0.0")
    
    logger.info(f"🚀 Starting TraderX API Server on {host}:{port}")
    
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=True,
        log_level="info"
    )
