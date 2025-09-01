# Alpaca-main Adoption Plan for TraderX

This document analyzes the `alpaca-main` repo (cloned under `third_party/alpaca-main`) and outlines a precise adoption plan for TraderX without disturbing existing code and tests.

## Summary of alpaca-main

- Stack: Django REST + DRF + Channels (WebSockets), Celery + Redis, PostgreSQL, React (Vite), Nginx. Helm chart + Docker Compose. MIT licensed.
- Features:
  - Watchlists and Asset models; Alpaca account binding
  - Historical OHLCV caching to DB
  - Real-time WebSocket streaming (Django mgmt command) from Alpaca feeds
  - Task orchestration via Celery (periodic fetch, cache warming)
  - Full infra stack with logs (Vector→Loki) and monitoring (Flower)

## What to Adopt for TraderX

- WebSocket streaming pattern: long-lived client process, reconnect + backoff, broadcast to app via event bus; adapt to FastAPI/Starlette instead of Django Channels.
- Task orchestration: Celery/Redis for scheduled jobs (optional) for nightly data backfills; keep DuckDB as the analytical store.
- Ops stack: Vector→Loki and Helm charts inspiration for production.
- Frontend ideas: watchlist/ticker UX patterns only (we have our own React shell).

## What NOT to Adopt

- Do not introduce Django to TraderX. Keep TraderX’s DDD ports, FastAPI (if needed), and NautilusTrader integration.
- Do not replace DuckDB with Postgres for market bars. Postgres can be used for user/session/meta later.

## Architecture Mapping

- `MarketDataPort.fetch_ohlcv` ← Alpaca historical bars endpoint → ingest to DuckDB, return pandas DataFrame.
- `MarketDataPort.subscribe_ticks` ← Alpaca streaming (websocket) → wrap tick into domain QuoteTick/TradeTick; publish over event bus.
- `BrokerPort` methods ← Alpaca orders/positions/accounts endpoints → map to domain OrderRequest/Response, Position, Money.

## Adapter Design (Minimal Viable Integration)

- Package: `traderx/market/alpaca_adapter`.
- Classes:
  - `AlpacaMarketDataAdapter(MarketDataPort)`
  - `AlpacaBrokerAdapter(BrokerPort)`
- Config (env): `ALPACA_API_KEY`, `ALPACA_API_SECRET`, `ALPACA_PAPER=true`, `ALPACA_BASE=https://paper-api.alpaca.markets`.
- Dependencies: prefer `alpaca-py` (official) or `alpaca-trade-api` (legacy). Implement async wrappers where necessary.

## Data Flow

1) Historical bars: call Alpaca → normalize → write to DuckDB (via DuckDBAdapter.ingest) → return DataFrame.
2) Live ticks: connect websocket → map into domain events → publish to `InMemoryEventBus` → optional fan-out via FastAPI WS.
3) Orders: validate via RiskPort → Alpaca order API → emit domain events.

## Phased Delivery

1) Phase A (MarketData): OHLCV fetch, instruments fetch; optional simple WS client streaming to logs.
2) Phase B (Broker): place/modify/cancel, positions/balance; paper trading only.
3) Phase C (Streaming): subscribe_ticks integrated with event bus; reconnect + backoff; metrics.
4) Phase D (Ops): Celery for scheduled backfills, Vector→Loki logging.

## Acceptance

- Contract tests for `MarketDataPort` and `BrokerPort` pass with Alpaca adapters (paper env).
- End-to-end: place a paper order and receive order event.
- Historical fetch returns DataFrame with required columns; ingest to DuckDB verified.

