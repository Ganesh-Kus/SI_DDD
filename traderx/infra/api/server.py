import os
from datetime import datetime, timedelta
from typing import Optional

from fastapi import FastAPI, Query, HTTPException
from fastapi import Body
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from traderx.market.duckdb_adapter.duckdb_adapter import DuckDBAdapter
from broker.tradehull_broker import get_broker
import pandas as pd
import os


DUCKDB_PATH = os.environ.get("DUCKDB_PATH", "data/duckdb/bars.duckdb")


class OHLCVResponse(BaseModel):
  time: list[str]
  open: list[float]
  high: list[float]
  low: list[float]
  close: list[float]
  volume: list[int]


app = FastAPI(title="TraderX API", version="0.1.0")

# Dev CORS for local frontend
app.add_middleware(
  CORSMiddleware,
  allow_origins=["*"],
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)


@app.get("/api/health")
async def health():
  return {"status": "ok", "duckdb": DUCKDB_PATH}


@app.get("/api/instruments")
async def instruments(symbol: Optional[str] = None, query: Optional[str] = None, limit: int = 50):
  adapter = DuckDBAdapter(db_path=DUCKDB_PATH)
  await adapter.initialize()
  try:
    symbols = [symbol] if symbol else None
    items = await adapter.get_instruments(symbols)
    # Fallback: derive distinct symbols from bars if instruments empty
    if not items:
      try:
        df = adapter._connection.execute("SELECT DISTINCT symbol FROM bars LIMIT ?", [limit]).fetchdf()
        items = []
        for s in df['symbol'].tolist():
          items.append(type('X',(object,),{'symbol':s,'name':None,'exchange':None,'instrument_type':None,'lot_size':None,'tick_size':None})())
      except Exception:
        pass
    # Apply query filter and limit
    result = []
    q = (query or '').lower().strip()
    for i in items:
      if q and q not in (getattr(i, 'symbol', '') or '').lower():
        continue
      result.append({
        'symbol': getattr(i, 'symbol', None),
        'name': getattr(i, 'name', None),
        'exchange': getattr(i, 'exchange', None),
        'instrument_type': getattr(i, 'instrument_type', None),
        'lot_size': getattr(i, 'lot_size', None),
        'tick_size': getattr(i, 'tick_size', None),
      })
      if len(result) >= limit:
        break
    return {"items": result}
  finally:
    await adapter.close()


def _normalize_tf(tf: str) -> str:
  m = tf.lower().strip()
  mapping = {
    '1m': '1T', '1min': '1T', '1': '1T',
    '5m': '5T', '5': '5T',
    '15m': '15T', '15': '15T',
    '30m': '30T', '30': '30T',
    '1h': '1H', '60': '1H', '60m': '1H',
    '2h': '2H', '4h': '4H',
    '1d': '1D', 'd': '1D', 'day': '1D'
  }
  return mapping.get(m, tf)


@app.get("/api/ohlcv", response_model=OHLCVResponse)
async def ohlcv(
  symbol: str = Query(..., description="Trading symbol, e.g., RELIANCE-EQ"),
  timeframe: str = Query("1T", description="Timeframe like 1T,5T,15T,1H,1D"),
  start: Optional[str] = Query(None, description="ISO start time"),
  end: Optional[str] = Query(None, description="ISO end time"),
):
  # Time range defaults: last 1 day if not provided
  end_dt = datetime.fromisoformat(end) if end else datetime.now()
  start_dt = datetime.fromisoformat(start) if start else end_dt - timedelta(days=1)

  adapter = DuckDBAdapter(db_path=DUCKDB_PATH)
  await adapter.initialize()
  try:
    tf = _normalize_tf(timeframe)
    df = await adapter.fetch_ohlcv(symbol=symbol, timeframe=tf, start=start_dt, end=end_dt)
    if df.empty:
      return OHLCVResponse(time=[], open=[], high=[], low=[], close=[], volume=[])
    return OHLCVResponse(
      time=[ts.isoformat() for ts in df["timestamp"].tolist()],
      open=[float(x) for x in df["open"].tolist()],
      high=[float(x) for x in df["high"].tolist()],
      low=[float(x) for x in df["low"].tolist()],
      close=[float(x) for x in df["close"].tolist()],
      volume=[int(x) for x in df["volume"].tolist()],
    )
  except ValueError as ve:
    raise HTTPException(status_code=400, detail=str(ve))
  finally:
    await adapter.close()


class BacktestRequest(BaseModel):
  symbols: list[str]
  timeframe: str = '1m'
  start: Optional[str] = None
  end: Optional[str] = None
  initial_capital: float = 100000.0


class BacktestEquity(BaseModel):
  time: list[str]
  equity: list[float]


class BacktestTrade(BaseModel):
  id: str
  entryTime: str
  exitTime: Optional[str] = None
  side: str
  qty: int
  entry: float
  exit: Optional[float] = None
  gross: Optional[float] = None
  net: Optional[float] = None


class BacktestResponse(BaseModel):
  equity: BacktestEquity
  trades: list[BacktestTrade]


@app.post("/api/backtest", response_model=BacktestResponse)
async def backtest(req: BacktestRequest = Body(...)):
  symbol = req.symbols[0] if req.symbols else None
  if not symbol:
    raise HTTPException(status_code=400, detail="symbols required")
  end_dt = datetime.fromisoformat(req.end) if req.end else datetime.now()
  start_dt = datetime.fromisoformat(req.start) if req.start else end_dt - timedelta(days=5)
  adapter = DuckDBAdapter(db_path=DUCKDB_PATH)
  await adapter.initialize()
  try:
    # Try full BacktestEngine first; fallback to simple path on error
    try:
      from traderx.engines.backtest_engine import BacktestEngine as TXBacktestEngine, BacktestConfig as TXBacktestConfig
      from traderx.infra.events import InMemoryEventBus
      from traderx.domain.models.aggregates import Strategy
      tf = _normalize_tf(req.timeframe)
      cfg = TXBacktestConfig(start_date=start_dt, end_date=end_dt, initial_capital=req.initial_capital, symbols=[symbol], timeframe=tf)
      bus = InMemoryEventBus()
      engine = TXBacktestEngine(market_data_adapter=adapter, event_bus=bus, config=cfg)
      strat = Strategy(name='API_Backtest', parameters={})
      result = await engine.run_backtest(strat)
      ec = result.equity_curve.sort_values('timestamp')
      times = [pd.to_datetime(t).isoformat() for t in ec['timestamp'].tolist()]
      equities = [float(v) for v in ec['equity'].tolist()]
      trades: list[BacktestTrade] = []
      try:
        for tr in result.trades:
          entry_time = getattr(tr, 'entry_time', None) or getattr(tr, 'executed_at', None) or getattr(tr, 'timestamp', None)
          exit_time = getattr(tr, 'exit_time', None)
          side = getattr(getattr(tr, 'side', None), 'value', None) or str(getattr(tr, 'side', 'long')).lower()
          qty = int(getattr(getattr(tr, 'quantity', None), 'value', 1))
          price_obj = getattr(tr, 'price', None)
          entry_price = float(price_obj.to_float()) if hasattr(price_obj, 'to_float') else float(getattr(tr, 'price', 0.0))
          trades.append(BacktestTrade(
            id=str(getattr(getattr(tr, 'trade_id', None), 'value', len(trades)+1)),
            entryTime=pd.to_datetime(entry_time).isoformat() if entry_time else times[0],
            exitTime=pd.to_datetime(exit_time).isoformat() if exit_time else None,
            side=side if side in ('long','short') else 'long',
            qty=qty,
            entry=entry_price,
          ))
      except Exception:
        pass
      return BacktestResponse(equity=BacktestEquity(time=times, equity=equities), trades=trades)
    except Exception:
      tf = _normalize_tf(req.timeframe)
      df = await adapter.fetch_ohlcv(symbol=symbol, timeframe=tf, start=start_dt, end=end_dt)
      if df.empty:
        return BacktestResponse(equity=BacktestEquity(time=[], equity=[]), trades=[])
      df = df.sort_values('timestamp')
      prices = df['close'].astype(float).values
      times = [pd.to_datetime(t).isoformat() for t in df['timestamp'].values]
      equity = []
      cap = float(req.initial_capital)
      equity.append(cap)
      for i in range(1, len(prices)):
        prev = prices[i-1] if prices[i-1] else prices[i]
        r = (prices[i] - prev) / prev if prev else 0.0
        cap = cap * (1.0 + r)
        equity.append(cap)
      s = pd.Series(prices)
      sma = s.rolling(9, min_periods=1).mean().values
      trades2: list[BacktestTrade] = []
      in_pos = False
      entry_idx = None
      for i in range(1, len(prices)):
        if not in_pos and prices[i-1] <= sma[i-1] and prices[i] > sma[i]:
          in_pos = True
          entry_idx = i
          trades2.append(BacktestTrade(
            id=f"T{len(trades2)+1}", entryTime=times[i], side='long', qty=1, entry=float(prices[i])
          ))
        elif in_pos and prices[i-1] >= sma[i-1] and prices[i] < sma[i]:
          in_pos = False
          if trades2 and entry_idx is not None:
            t = trades2[-1]
            t.exitTime = times[i]
            t.exit = float(prices[i])
            pnl = (t.exit - t.entry) * t.qty
            t.gross = float(pnl)
            t.net = float(pnl)
          entry_idx = None
      return BacktestResponse(
        equity=BacktestEquity(time=times, equity=[float(x) for x in equity]),
        trades=trades2
      )
  finally:
    await adapter.close()


class PlaceOrderRequest(BaseModel):
  tradingsymbol: str
  exchange: str = 'NSE'
  quantity: int
  order_type: str = 'MARKET'
  transaction_type: str = 'BUY'
  trade_type: str = 'MIS'
  price: Optional[float] = 0.0
  trigger_price: Optional[float] = 0.0
  dry_run: Optional[bool] = None


class PlaceOrderResponse(BaseModel):
  order_id: str
  status: str


@app.post("/api/orders/place", response_model=PlaceOrderResponse)
async def place_order(req: PlaceOrderRequest):
  # sandbox by default; override with TRADERX_ORDER_SANDBOX=false
  sandbox_env = os.getenv('TRADERX_ORDER_SANDBOX', 'true').lower() != 'false'
  dry_run = sandbox_env if req.dry_run is None else req.dry_run
  if dry_run:
    return PlaceOrderResponse(order_id=f"dry_{int(datetime.now().timestamp())}", status='DRY_RUN')
  # Real call
  br = get_broker()
  oid = br.order_placement(
    tradingsymbol=req.tradingsymbol,
    exchange=req.exchange,
    quantity=req.quantity,
    price=req.price or 0,
    trigger_price=req.trigger_price or 0,
    order_type=req.order_type,
    transaction_type=req.transaction_type,
    trade_type=req.trade_type,
  )
  return PlaceOrderResponse(order_id=str(oid), status='PLACED')


class ModifyOrderRequest(BaseModel):
  order_id: str
  order_type: str = 'LIMIT'
  quantity: Optional[int] = None
  price: Optional[float] = None
  trigger_price: Optional[float] = None
  validity: str = 'DAY'


@app.post("/api/orders/modify")
async def modify_order(req: ModifyOrderRequest):
  sandbox_env = os.getenv('TRADERX_ORDER_SANDBOX', 'true').lower() != 'false'
  if sandbox_env:
    return { 'order_id': req.order_id, 'status': 'DRY_RUN_MODIFIED' }
  br = get_broker()
  br.modify_order(order_id=req.order_id, order_type=req.order_type, quantity=req.quantity, price=req.price, trigger_price=req.trigger_price, validity=req.validity)
  return { 'order_id': req.order_id, 'status': 'MODIFIED' }


class CancelOrderRequest(BaseModel):
  order_id: str


@app.post("/api/orders/cancel")
async def cancel_order(req: CancelOrderRequest):
  sandbox_env = os.getenv('TRADERX_ORDER_SANDBOX', 'true').lower() != 'false'
  if sandbox_env:
    return { 'order_id': req.order_id, 'status': 'DRY_RUN_CANCELLED' }
  br = get_broker()
  ok = br.cancel_order(req.order_id)
  return { 'order_id': req.order_id, 'status': 'CANCELLED' if ok else 'NOT_FOUND' }


class DepthResponse(BaseModel):
  symbol: str
  level: int
  bids: list
  asks: list
  timestamp: Optional[float] = None


@app.get("/api/depth", response_model=DepthResponse)
async def depth(symbol: str, level: int = 5, exchange_segment: int = 1):
  br = get_broker()
  if level >= 20:
    data = br.get_20_level_depth(symbol, exchange_segment=exchange_segment) or {}
    raw = data.get('data') if isinstance(data, dict) else None
    return DepthResponse(symbol=symbol, level=20, bids=raw.get('bids', []) if isinstance(raw, dict) else [], asks=raw.get('asks', []) if isinstance(raw, dict) else [], timestamp=data.get('timestamp') if isinstance(data, dict) else None)
  else:
    q = br.get_quote_data(symbol) or {}
    d = q.get('depth') if isinstance(q, dict) else None
    return DepthResponse(symbol=symbol, level=5, bids=(d.get('bids', []) if isinstance(d, dict) else []), asks=(d.get('asks', []) if isinstance(d, dict) else []), timestamp=None)


class WatchItem(BaseModel):
  symbol: str
  time: list[str]
  close: list[float]


@app.get("/api/watchlist")
async def watchlist(symbols: Optional[str] = None, timeframe: str = '1m', points: int = 120):
  # symbols: comma-separated list
  syms = [s.strip() for s in (symbols or '').split(',') if s.strip()]
  if not syms:
    # fallback to sample from bars
    syms = []
    adapter = DuckDBAdapter(db_path=DUCKDB_PATH)
    await adapter.initialize()
    try:
      df = adapter._connection.execute("SELECT DISTINCT symbol FROM bars LIMIT 6").fetchdf()
      syms = df['symbol'].tolist()
    finally:
      await adapter.close()
  end_dt = datetime.now()
  tf = _normalize_tf(timeframe)
  # estimate start by points * interval
  delta_map = { '1T': timedelta(minutes=points+10), '5T': timedelta(minutes=points*5+10), '15T': timedelta(minutes=points*15+10), '30T': timedelta(minutes=points*30+10), '1H': timedelta(hours=points+2), '1D': timedelta(days=points+2) }
  delta = delta_map.get(tf, timedelta(minutes=points+10))
  start_dt = end_dt - delta
  items: list[WatchItem] = []
  adapter = DuckDBAdapter(db_path=DUCKDB_PATH)
  await adapter.initialize()
  try:
    for s in syms:
      df = await adapter.fetch_ohlcv(symbol=s, timeframe=tf, start=start_dt, end=end_dt)
      if df is None or df.empty:
        items.append(WatchItem(symbol=s, time=[], close=[]))
      else:
        df = df.sort_values('timestamp')
        # take last N points
        df = df.tail(points)
        items.append(WatchItem(symbol=s, time=[pd.to_datetime(t).isoformat() for t in df['timestamp'].tolist()], close=[float(x) for x in df['close'].tolist()]))
    return { 'items': [i.dict() for i in items] }
  finally:
    await adapter.close()


@app.get("/api/summary")
async def summary():
  # Best-effort snapshot
  out = { 'positions': 0, 'orders': 0, 'net_pnl': 0.0 }
  try:
    br = get_broker()
    try:
      pos = br.get_positions()
      out['positions'] = len(pos) if hasattr(pos, '__len__') else 0
    except Exception:
      pass
    try:
      ob = br.get_orderbook()
      out['orders'] = len(ob) if hasattr(ob, '__len__') else 0
    except Exception:
      pass
  except Exception:
    pass
  return out


def main():
  import uvicorn
  uvicorn.run("traderx.infra.api.server:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
  main()
