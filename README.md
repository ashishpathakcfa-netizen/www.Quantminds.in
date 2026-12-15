# StratDesk Pro — NSE / BSE Live Option Strategy Sheets

A localhost FastAPI + WebSocket trading terminal for live NSE & BSE option strategy matrices, powered by **Fyers API v3** with a realistic live simulator and NSE public fallback.

## Features
- **Live Strategy Sheets (2x2 Matrix Grid)**:
  - **Ratio (1:2)**: Call & Put 1:2 spreads with configurable width range (`Range`) and `CE >=` / `PE >=` short-premium filters.
  - **Custom Butterfly**: Instant ratio presets (`1:3:2`, `1:4:3`, `1:5:4`, `2:5:3`) across Call & Put wings.
  - **Butterfly (1:2:1)**: Symmetric 3-leg Call & Put butterflies.
  - **Pulse (1:3:3:1)**: 4-leg Call & Put pulse matrices.
- **Payoff Inspector Modal**: Click any matrix cell to view exact legs, net cash per unit/lot, max profit/loss, breakevens, SVG payoff diagram, and Fyers contract symbols.
- **6-Index Watchlist & Mini Option Chain**: `SENSEX`, `BANKNIFTY`, `FINNIFTY`, `MIDCPNIFTY`, `BANKEX`, `NIFTY` with live Spot, DTE, ATM Straddle, PCR, and VIX.
- **Cross-Index Screener & Full Option Chain**: Dedicated tabs to rank top setups across all 6 indices and inspect full OI / IV% chains.
- **Fyers API v3 Integration**: 1-click OAuth2 login or direct `access_token` configuration right inside the browser UI (`Fyers API` button).
- **International Pro Themes**: Toggle between Institutional Light and Midnight Pro Dark modes.

## Quick Start
1. Double-click `start_server.bat` or run:
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
2. Open `http://localhost:8000` in your browser.
3. Click **Fyers API** in the top bar:
   - Enter your **Fyers App ID** (e.g. `XXXXXXXX-100`), **Secret Key**, and ensure your Fyers Dashboard redirect URL is set to `http://localhost:8000/api/fyers/callback`.
   - Click **1-Click Fyers OAuth Login** (or paste an existing `access_token`), then switch the source selector to **Fyers Live**.
