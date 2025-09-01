# TraderX Frontend UI/UX Adoption Plan

This document adapts the "UI/UX Design Document – Professional Trading App" to TraderX. It defines scope, structure, theming, and the initial implementation plan for a React + TypeScript frontend aligned with Backtest, Replay, and Live workflows.

## Goals

- Unify Backtest, Replay, and Live views with a single visual/interaction model.
- Deliver Plotly-based charting with a TradingView-like dark theme.
- Provide Strategy Library loading, parameter forms, presets, and reporting.
- Keep the UI modular, testable, and data-source agnostic (works with current Streamlit and future APIs).

## Tech Stack (UI)

- React + TypeScript + Vite
- Plotly.js + react-plotly.js
- Tailwind CSS (tokens via CSS variables)
- shadcn/ui components (Radix primitives) – optional, phased in
- Zustand for state, React Router for navigation

## Information Architecture

- Left Sidebar: Dashboard • Backtest Studio • Replay • Live Trade • Strategy Library • Logs • Settings
- Top Toolbar: Date range • Symbol • Interval • Template • Theme • Save View
- Main Grid: Chart stack on top; analytics below
- Right Panel: Contextual (params, orders, positions, alerts, inspector)

## Theming

- CSS variables exposed in `src/styles/tokens.css` and referenced by Plotly template (`src/lib/plotlyTemplate.ts`).
- Dark-first with a toggle for alternative palettes (color-blind safe).

## Pages (Initial Stubs)

- Dashboard: KPIs, watchlist, broker status
- Backtest Studio: Strategy select, params, data; charts (price, equity, drawdown); analytics panels; trades table
- Replay: Playback bar, paper ticket, live-updating charts
- Live: Positions/Orders, risk caps, alerts
- Strategy Library: Grid of strategy cards; parameter form drawer

## State & Data Flow

- Global store (Zustand): app/session theme, layout, selections
- Feature stores: backtest runs, replay session, live connection, strategies
- Data sourcing: adapter layer to support current backends (in-memory/mock) and future HTTP/WebSocket APIs

## Short-Term Deliverables

1) Frontend scaffold (Vite + React TS)
2) Theme tokens + Plotly template
3) Routes + page shells + sidebar/topbar
4) Minimal charts (candles, equity, drawdown) with mock data
5) Trades table scaffold

## Acceptance Checklist

- Crosshair sync across visible charts (scaffolded; wiring to follow)
- Candle, equity, drawdown visible by default in Backtest Studio
- Trades table row highlights markers (stub)
- Replay controls skeleton with speed/step (stub)
- Live view shows disabled controls when disconnected (stub)
- Param form scaffold with presets
- Heatmap and distribution panels have placeholders
- Export stubs for HTML/CSV/PNG

## Next Steps

- Define API contracts (HTTP/WebSocket) for: runs, trades, orders, positions, alerts, logs
- Implement data adapters tying to TraderX engines/backtests
- Wire crosshair sync, lasso select → table filters
- Add optimization/batch runs UI with progress

