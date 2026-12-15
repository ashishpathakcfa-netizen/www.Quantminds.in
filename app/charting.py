"""OHLCV historical & live candle provider for the TradingView-style charting terminal."""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.config import INDICES
from app.watchlist import CATALOG_BY_SYMBOL, STOCK_BASE_MAP

IST = timezone(timedelta(hours=5, minutes=30))

INTERVAL_CONFIG: dict[str, dict[str, Any]] = {
    "1m": {"fyers": "1", "yahoo": "1m", "range": "1d", "binance": "1m", "secs": 60, "count": 200},
    "3m": {"fyers": "3", "yahoo": "2m", "range": "5d", "binance": "3m", "secs": 180, "count": 200},
    "5m": {"fyers": "5", "yahoo": "5m", "range": "5d", "binance": "5m", "secs": 300, "count": 200},
    "15m": {"fyers": "15", "yahoo": "15m", "range": "1mo", "binance": "15m", "secs": 900, "count": 200},
    "30m": {"fyers": "30", "yahoo": "30m", "range": "1mo", "binance": "30m", "secs": 1800, "count": 200},
    "1h": {"fyers": "60", "yahoo": "60m", "range": "3mo", "binance": "1h", "secs": 3600, "count": 200},
    "4h": {"fyers": "240", "yahoo": "60m", "range": "6mo", "binance": "4h", "secs": 14400, "count": 200},
    "1D": {"fyers": "D", "yahoo": "1d", "range": "2y", "binance": "1d", "secs": 86400, "count": 240},
    "1W": {"fyers": "W", "yahoo": "1wk", "range": "5y", "binance": "1w", "secs": 604800, "count": 200},
    "1M": {"fyers": "M", "yahoo": "1mo", "range": "10y", "binance": "1M", "secs": 2592000, "count": 120},
}


def _synth_ohlcv(symbol: str, base_price: float, interval: str) -> list[dict[str, Any]]:
    cfg = INTERVAL_CONFIG.get(interval, INTERVAL_CONFIG["1D"])
    count = int(cfg["count"])
    secs = int(cfg["secs"])
    rng = random.Random(sum(ord(c) for c in symbol.upper()) * 131 + secs)

    now = datetime.now(IST)
    # Build backwards from base_price so latest candle closes near base_price
    closes = [base_price]
    vol_pct = 0.0025 if secs <= 300 else (0.006 if secs <= 14400 else 0.0115)
    for _ in range(count - 1):
        prev = closes[-1] / (1.0 + rng.gauss(0.0004, vol_pct))
        closes.append(max(0.01, prev))
    closes.reverse()

    decimals = 4 if base_price < 10 else 2
    candles: list[dict[str, Any]] = []
    for i in range(count):
        ts = now - timedelta(seconds=(count - 1 - i) * secs)
        cl = round(closes[i], decimals)
        op = round(closes[i - 1] if i > 0 else cl * (1.0 - rng.gauss(0, vol_pct * 0.4)), decimals)
        wick_up = abs(rng.gauss(0, vol_pct * 0.55)) * max(op, cl)
        wick_dn = abs(rng.gauss(0, vol_pct * 0.55)) * max(op, cl)
        hi = round(max(op, cl) + wick_up, decimals)
        lo = round(max(0.0001, min(op, cl) - wick_dn), decimals)
        vol = int(rng.uniform(12000, 185000))
        candles.append(
            {
                "ts": int(ts.timestamp()),
                "time": ts.strftime("%d %b %y") if secs >= 86400 else ts.strftime("%d %b %H:%M"),
                "open": op,
                "high": hi,
                "low": lo,
                "close": cl,
                "volume": vol,
            }
        )
    return candles


def _yahoo_symbol(symbol: str) -> str | None:
    u = symbol.upper()
    if u in INDICES:
        mapping = {
            "NIFTY": "^NSEI",
            "BANKNIFTY": "^NSEBANK",
            "SENSEX": "^BSESN",
            "FINNIFTY": "NIFTY_FIN_SERVICE.NS",
        }
        return mapping.get(u)
    if u.startswith("NSE:") and u.endswith("-EQ"):
        return u.replace("NSE:", "").replace("-EQ", "") + ".NS"
    if u.startswith("NSE:") and "INDIAVIX" in u:
        return "^INDIAVIX"
    if u.startswith("^") or u.endswith("=X") or u.endswith("=F") or u == "DX-Y.NYB":
        return u
    if ":" not in u and not u.endswith("USDT"):
        return u
    return None


async def fetch_ohlcv(
    symbol: str,
    interval: str = "1D",
    fyers_client: Any = None,
    live_spot: float | None = None,
) -> dict[str, Any]:
    cfg = INTERVAL_CONFIG.get(interval, INTERVAL_CONFIG["1D"])
    sym_u = symbol.strip().upper()
    meta = CATALOG_BY_SYMBOL.get(sym_u, {})
    label = meta.get("label") or sym_u
    kind = meta.get("kind") or "SYMBOL"
    base_p = live_spot or STOCK_BASE_MAP.get(sym_u) or (
        INDICES[sym_u].default_spot if sym_u in INDICES else 1500.0
    )

    candles: list[dict[str, Any]] = []
    source = "simulated"

    # 1. Fyers historical API if configured & NSE/BSE symbol
    fyers_sym = INDICES[sym_u].fyers_symbol if sym_u in INDICES else sym_u
    if fyers_client is not None and (fyers_sym.startswith("NSE:") or fyers_sym.startswith("BSE:")):
        try:
            now_d = datetime.now(IST).date()
            days_back = 720 if cfg["fyers"] in ("D", "W", "M") else 30
            res = fyers_client.history(
                data={
                    "symbol": fyers_sym,
                    "resolution": cfg["fyers"],
                    "date_format": "1",
                    "range_from": (now_d - timedelta(days=days_back)).isoformat(),
                    "range_to": now_d.isoformat(),
                    "cont_flag": "1",
                }
            )
            if isinstance(res, dict) and res.get("s") == "ok" and res.get("candles"):
                for row in res["candles"][-240:]:
                    ts = datetime.fromtimestamp(row[0], tz=IST)
                    candles.append(
                        {
                            "ts": int(row[0]),
                            "time": ts.strftime("%d %b %y") if cfg["secs"] >= 86400 else ts.strftime("%d %b %H:%M"),
                            "open": float(row[1]),
                            "high": float(row[2]),
                            "low": float(row[3]),
                            "close": float(row[4]),
                            "volume": int(row[5]),
                        }
                    )
                source = "fyers"
        except Exception:
            candles = []

    # 2. Binance for Crypto (*USDT)
    if not candles and sym_u.endswith("USDT"):
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                r = await client.get(
                    "https://api.binance.com/api/v3/klines",
                    params={"symbol": sym_u, "interval": cfg["binance"], "limit": cfg["count"]},
                )
                if r.status_code == 200:
                    for row in r.json():
                        ts = datetime.fromtimestamp(row[0] / 1000.0, tz=IST)
                        candles.append(
                            {
                                "ts": int(row[0] // 1000),
                                "time": ts.strftime("%d %b %y") if cfg["secs"] >= 86400 else ts.strftime("%d %b %H:%M"),
                                "open": float(row[1]),
                                "high": float(row[2]),
                                "low": float(row[3]),
                                "close": float(row[4]),
                                "volume": round(float(row[5]), 2),
                            }
                        )
                    source = "binance"
        except Exception:
            candles = []

    # 3. Yahoo Finance for Global Indices, Global Stocks, Commodities, Forex, Volatility
    if not candles:
        y_sym = _yahoo_symbol(sym_u)
        if y_sym:
            try:
                async with httpx.AsyncClient(
                    timeout=4.5, headers={"User-Agent": "Mozilla/5.0"}
                ) as client:
                    r = await client.get(
                        f"https://query1.finance.yahoo.com/v8/finance/chart/{y_sym}",
                        params={"interval": cfg["yahoo"], "range": cfg["range"]},
                    )
                    if r.status_code == 200:
                        result = (r.json().get("chart", {}).get("result") or [None])[0]
                        if result:
                            ts_list = result.get("timestamp") or []
                            q = (result.get("indicators", {}).get("quote") or [{}])[0]
                            opens = q.get("open") or []
                            highs = q.get("high") or []
                            lows = q.get("low") or []
                            closes = q.get("close") or []
                            vols = q.get("volume") or []
                            for i, t_raw in enumerate(ts_list):
                                if i >= len(closes) or closes[i] is None or opens[i] is None:
                                    continue
                                ts = datetime.fromtimestamp(t_raw, tz=IST)
                                candles.append(
                                    {
                                        "ts": int(t_raw),
                                        "time": ts.strftime("%d %b %y") if cfg["secs"] >= 86400 else ts.strftime("%d %b %H:%M"),
                                        "open": round(float(opens[i]), 4 if base_p < 10 else 2),
                                        "high": round(float(highs[i] or closes[i]), 4 if base_p < 10 else 2),
                                        "low": round(float(lows[i] or closes[i]), 4 if base_p < 10 else 2),
                                        "close": round(float(closes[i]), 4 if base_p < 10 else 2),
                                        "volume": int(vols[i] or 0) if i < len(vols) else 0,
                                    }
                                )
                            candles = candles[-240:]
                            if candles:
                                source = "yahoo"
            except Exception:
                candles = []

    if not candles:
        candles = _synth_ohlcv(sym_u, float(base_p), interval)

    last_c = candles[-1]
    prev_c = candles[-2] if len(candles) >= 2 else last_c
    chg = round(last_c["close"] - prev_c["close"], 4 if last_c["close"] < 10 else 2)
    chg_pct = round((chg / prev_c["close"]) * 100.0, 2) if prev_c["close"] else 0.0

    return {
        "symbol": sym_u,
        "label": label,
        "kind": kind,
        "interval": interval,
        "source": source,
        "last": last_c["close"],
        "change": chg,
        "change_pct": chg_pct,
        "candles": candles,
    }
