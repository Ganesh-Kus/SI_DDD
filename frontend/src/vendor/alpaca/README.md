This folder vendors selected UI source from the `alpaca-main` project for reference/adaptation.

Included:
- `graphs/` — charts page/components using `lightweight-charts`
- `shared/lib/functions.ts` — helper functions used by graphs

Notes:
- These files are not wired into TraderX build; they serve as a design/code reference for migration.
- License: alpaca-main is MIT licensed. Retain original licensing in `third_party/alpaca-main/LICENSE`.
- When adopting, prefer adapting code to TraderX stack (React + Plotly), or add `lightweight-charts` if you want a direct port.

