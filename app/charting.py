"""OHLCV historical & live candle provider for the TradingView-style charting terminal."""

from __future__ import annotations

import asyncio
import math
import random
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.config import INDICES
from app.symbols import CATALOG_BY_SYMBOL, STOCK_BASE_MAP

IST = timezone(timedelta(hours=5, minutes=30))

# In-memory cache of (fetched_ts, candles, source) per (symbol, interval)
_OHLCV_CACHE: dict[tuple[str, str], tuple[float, list[dict[str, Any]], str]] = {}
_CACHE_TTL_SECS = 300.0

INTERVAL_CONFIG: dict[str, dict[str, Any]] = {
    "1m": {"fyers": "1", "yahoo": "1m", "range": "1d", "binance": "1m", "secs": 60, "count": 200},
    "3m": {"fyers": "3", "yahoo": "2m", "range": "5d", "binance": "3m", "secs": 180, "count": 200},
    "5m": {"fyers": "5", "yahoo": "5m", "range": "5d", "binance": "5m", "secs": 300, "count": 200},
    "15m": {"fyers": "15", "yahoo": "15m", "range": "1mo", "binance": "15m", "secs": 900, "count": 200},
    "30m": {"fyers": "30", "yahoo": "30m", "range": "1mo", "binance": "30m", "secs": 1800, "count": 200},
    "1h": {"fyers": "60", "yahoo": "60m", "range": "3mo", "binance": "1h", "secs": 3600, "count": 200},
    "4h": {"fyers": "240", "yahoo": "60m", "range": "6mo", "binance": "4h", "secs": 14400, "count": 200},
    "1D": {"fyers": "D", "yahoo": "1d", "range": "max", "binance": "1d", "secs": 86400, "count": 5000},
    "1W": {"fyers": "W", "yahoo": "1wk", "range": "max", "binance": "1w", "secs": 604800, "count": 1500},
    "1M": {"fyers": "M", "yahoo": "1mo", "range": "max", "binance": "1M", "secs": 2592000, "count": 400},
}


def _synth_ohlcv(symbol: str, base_price: float, interval: str) -> list[dict[str, Any]]:
    cfg = INTERVAL_CONFIG.get(interval, INTERVAL_CONFIG["1D"])
    count = int(cfg["count"])
    secs = int(cfg["secs"])
    rng = random.Random(sum(ord(c) for c in symbol.upper()) * 131 + secs)

    now = datetime.now(IST)
    # Build timestamps: for 1D use trading weekdays so 5000 bars spans ~20 calendar years
    timestamps: list[datetime] = []
    if secs == 86400:
        cur = now
        while len(timestamps) < count:
            if cur.weekday() < 5:
                timestamps.append(cur)
            cur -= timedelta(days=1)
        timestamps.reverse()
    elif secs >= 2592000:
        cur = now
        for i in range(count):
            timestamps.append(cur - timedelta(days=30 * i))
        timestamps.reverse()
    else:
        timestamps = [now - timedelta(seconds=(count - 1 - i) * secs) for i in range(count)]

    # Build backwards from base_price so latest candle closes near base_price
    closes = [base_price]
    vol_pct = 0.0025 if secs <= 300 else (0.006 if secs <= 14400 else 0.0115)
    for _ in range(count - 1):
        prev = closes[-1] / (1.0 + rng.gauss(0.00035, vol_pct))
        closes.append(max(0.01, prev))
    closes.reverse()

    decimals = 4 if base_price < 10 else 2
    candles: list[dict[str, Any]] = []
    for i in range(count):
        ts = timestamps[i]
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
            "MIDCPNIFTY": "NIFTY_MIDCAP_100.NS",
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


def _fetch_fyers_chunks(
    fyers_client: Any,
    fyers_sym: str,
    resolution: str,
    secs: int,
    total_days: int,
    chunk_days: int,
) -> list[dict[str, Any]]:
    """Fetch maximum Fyers history in `chunk_days` windows (Fyers caps ~366d/req)."""
    now_d = datetime.now(IST).date()
    by_ts: dict[int, dict[str, Any]] = {}
    end_d = now_d
    earliest_d = now_d - timedelta(days=total_days)
    empty_streak = 0

    while end_d > earliest_d:
        start_d = max(earliest_d, end_d - timedelta(days=chunk_days))
        res = fyers_client.history(
            data={
                "symbol": fyers_sym,
                "resolution": resolution,
                "date_format": "1",
                "range_from": start_d.isoformat(),
                "range_to": end_d.isoformat(),
                "cont_flag": "1",
            }
        )
        time.sleep(0.22)
        if not (isinstance(res, dict) and res.get("s") == "ok" and res.get("candles")):
            empty_streak += 1
            if by_ts and empty_streak >= 2:
                break
            if not by_ts:
                break
        else:
            empty_streak = 0
            for row in res["candles"]:
                t_i = int(row[0])
                ts = datetime.fromtimestamp(t_i, tz=IST)
                by_ts[t_i] = {
                    "ts": t_i,
                    "time": ts.strftime("%d %b %y") if secs >= 86400 else ts.strftime("%d %b %H:%M"),
                    "open": float(row[1]),
                    "high": float(row[2]),
                    "low": float(row[3]),
                    "close": float(row[4]),
                    "volume": int(row[5]),
                }
        end_d = start_d - timedelta(days=1)

    return [by_ts[k] for k in sorted(by_ts.keys())]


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
    cache_key = (sym_u, interval)
    cached = _OHLCV_CACHE.get(cache_key)
    if cached and (time.time() - cached[0]) < _CACHE_TTL_SECS:
        candles = [dict(c) for c in cached[1]]
        source = cached[2]

    is_htf = cfg["range"] == "max"

    # 1. Fyers historical API (up to ~30 years = 10950 days on D/W/M)
    fyers_sym = INDICES[sym_u].fyers_symbol if sym_u in INDICES else sym_u
    if not candles and fyers_client is not None and (fyers_sym.startswith("NSE:") or fyers_sym.startswith("BSE:")):
        try:
            total_days = 10950 if cfg["fyers"] in ("D", "W", "M") else 30
            chunk_days = 360 if cfg["fyers"] in ("D", "W", "M") else 30
            candles = await asyncio.to_thread(
                _fetch_fyers_chunks,
                fyers_client,
                fyers_sym,
                cfg["fyers"],
                int(cfg["secs"]),
                total_days,
                chunk_days,
            )
            if candles:
                if not is_htf:
                    candles = candles[-int(cfg["count"]):]
                source = "fyers"
        except Exception:
            candles = []

    # 2. Binance for Crypto (*USDT) - paginate backwards up to full listing history on D/W/M
    if not candles and sym_u.endswith("USDT"):
        try:
            by_ts: dict[int, dict[str, Any]] = {}
            end_ms: int | None = None
            target = max(int(cfg["count"]), 6000) if is_htf else int(cfg["count"])
            async with httpx.AsyncClient(timeout=6.0) as client:
                while len(by_ts) < target:
                    params: dict[str, Any] = {
                        "symbol": sym_u,
                        "interval": cfg["binance"],
                        "limit": min(1000, target - len(by_ts)),
                    }
                    if end_ms is not None:
                        params["endTime"] = end_ms
                    r = await client.get("https://api.binance.com/api/v3/klines", params=params)
                    if r.status_code != 200:
                        break
                    rows = r.json()
                    if not rows:
                        break
                    for row in rows:
                        t_i = int(row[0] // 1000)
                        ts = datetime.fromtimestamp(row[0] / 1000.0, tz=IST)
                        by_ts[t_i] = {
                            "ts": t_i,
                            "time": ts.strftime("%d %b %y") if cfg["secs"] >= 86400 else ts.strftime("%d %b %H:%M"),
                            "open": float(row[1]),
                            "high": float(row[2]),
                            "low": float(row[3]),
                            "close": float(row[4]),
                            "volume": round(float(row[5]), 2),
                        }
                    if len(rows) < params["limit"]:
                        break
                    end_ms = int(rows[0][0]) - 1
            if by_ts:
                candles = [by_ts[k] for k in sorted(by_ts.keys())]
                if not is_htf:
                    candles = candles[-target:]
                source = "binance"
        except Exception:
            candles = []

    # 3. Yahoo Finance for Global Indices, Global Stocks, Commodities, Forex, Indian Fallback (range=max on D/W/M)
    if not candles:
        y_sym = _yahoo_symbol(sym_u)
        if y_sym:
            try:
                y_params = (
                    {"interval": cfg["yahoo"], "period1": 0, "period2": int(time.time())}
                    if is_htf
                    else {"interval": cfg["yahoo"], "range": cfg["range"]}
                )
                async with httpx.AsyncClient(
                    timeout=9.0, headers={"User-Agent": "Mozilla/5.0"}
                ) as client:
                    r = await client.get(
                        f"https://query1.finance.yahoo.com/v8/finance/chart/{y_sym}",
                        params=y_params,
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
                            if not is_htf:
                                candles = candles[-int(cfg["count"]):]
                            if candles:
                                source = "yahoo"
            except Exception:
                candles = []

    if not candles:
        candles = _synth_ohlcv(sym_u, float(base_p), interval)

    _OHLCV_CACHE[cache_key] = (time.time(), [dict(c) for c in candles], source)

    if live_spot and live_spot > 0 and candles:
        dec = 4 if live_spot < 10 else 2
        candles[-1]["close"] = round(float(live_spot), dec)
        candles[-1]["high"] = round(max(float(candles[-1]["high"]), float(live_spot)), dec)
        candles[-1]["low"] = round(min(float(candles[-1]["low"]), float(live_spot)), dec)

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


_STRAT_LEG_CACHE: dict[tuple[str, str], tuple[float, list[dict[str, Any]]]] = {}
_STRAT_LEG_TTL_SECS = 45.0


def _synth_strategy_ohlcv(
    seed_key: str,
    target_close: float,
    price_scale: float,
    interval: str,
    leg1_target: float = 0.0,
    leg_targets: list[float] | None = None,
) -> list[dict[str, Any]]:
    """Generate signed historical strategy candles ending cleanly at target_close."""
    cfg = INTERVAL_CONFIG.get(interval, INTERVAL_CONFIG["5m"])
    count = int(cfg["count"])
    secs = int(cfg["secs"])
    rng = random.Random(sum(ord(c) for c in seed_key.upper()) * 137 + secs)

    now = datetime.now(IST)
    timestamps: list[datetime] = []
    if secs == 86400:
        cur = now
        while len(timestamps) < count:
            if cur.weekday() < 5:
                timestamps.append(cur)
            cur -= timedelta(days=1)
        timestamps.reverse()
    elif secs >= 2592000:
        timestamps = [now - timedelta(days=30 * (count - 1 - i)) for i in range(count)]
    else:
        timestamps = [now - timedelta(seconds=(count - 1 - i) * secs) for i in range(count)]

    targets = list(leg_targets) if leg_targets else [float(leg1_target)]
    step_sigma = max(0.35, max(abs(target_close), price_scale, 8.0) * (0.009 if secs <= 300 else 0.018))
    closes = [float(target_close)]
    leg_series_all = [[max(0.05, float(t))] for t in targets]
    leg_sigmas = [max(0.15, s[0] * (0.008 if secs <= 300 else 0.016)) for s in leg_series_all]
    for _ in range(count - 1):
        closes.append(closes[-1] - rng.gauss(0.0, step_sigma))
        for k, s in enumerate(leg_series_all):
            s.append(max(0.05, s[-1] - rng.gauss(0.0, leg_sigmas[k])))
    closes.reverse()
    for s in leg_series_all:
        s.reverse()

    candles: list[dict[str, Any]] = []
    for i in range(count):
        ts = timestamps[i]
        cl = round(closes[i], 2)
        op = round(closes[i - 1] if i > 0 else cl - rng.gauss(0.0, step_sigma * 0.4), 2)
        wick_up = abs(rng.gauss(0.0, step_sigma * 0.55))
        wick_dn = abs(rng.gauss(0.0, step_sigma * 0.55))
        hi = round(max(op, cl) + wick_up, 2)
        lo = round(min(op, cl) - wick_dn, 2)
        lp = [round(s[i], 2) for s in leg_series_all]
        candles.append(
            {
                "ts": int(ts.timestamp()),
                "time": ts.strftime("%d %b %y") if secs >= 86400 else ts.strftime("%d %b %H:%M"),
                "open": op,
                "high": hi,
                "low": lo,
                "close": cl,
                "leg1": lp[0] if lp else 0.0,
                "leg_prices": lp,
                "volume": int(rng.uniform(4500, 95000)),
            }
        )
    return candles


async def _fetch_option_leg_candles(
    fyers_client: Any,
    symbol: str,
    interval: str,
) -> list[dict[str, Any]]:
    """Fetch option leg candles via Fyers history with short TTL cache to avoid rate limits."""
    cfg = INTERVAL_CONFIG.get(interval, INTERVAL_CONFIG["5m"])
    sym_u = symbol.strip().upper()
    if fyers_client is None or not (sym_u.startswith("NSE:") or sym_u.startswith("BSE:")):
        return []
    key = (sym_u, interval)
    cached = _STRAT_LEG_CACHE.get(key)
    if cached and (time.time() - cached[0]) < _STRAT_LEG_TTL_SECS:
        return [dict(c) for c in cached[1]]

    is_daily_or_higher = cfg["fyers"] in ("D", "W", "M")
    total_days = 90 if is_daily_or_higher else 15
    chunk_days = 90 if is_daily_or_higher else 15
    try:
        rows = await asyncio.to_thread(
            _fetch_fyers_chunks,
            fyers_client,
            sym_u,
            cfg["fyers"],
            int(cfg["secs"]),
            total_days,
            chunk_days,
        )
    except Exception:
        rows = []
    if rows:
        _STRAT_LEG_CACHE[key] = (time.time(), [dict(c) for c in rows])
    return rows


async def fetch_strategy_ohlcv(
    strategy_id: str,
    strategy_label: str,
    legs: list[dict[str, Any]],
    live_net_price: float,
    price_offset: float = 0.0,
    is_time_spread: bool = False,
    abs_price: bool = False,
    interval: str = "5m",
    fyers_client: Any = None,
) -> dict[str, Any]:
    """Build historical + live combined OHLCV candles for any multi-leg option strategy."""
    cfg = INTERVAL_CONFIG.get(interval, INTERVAL_CONFIG["5m"])
    unique_syms = list(dict.fromkeys(str(l.get("symbol") or "").strip().upper() for l in legs if l.get("symbol")))

    leg_series_by_sym: dict[str, list[dict[str, Any]]] = {}
    if fyers_client is not None and unique_syms:
        fetched = await asyncio.gather(
            *[_fetch_option_leg_candles(fyers_client, sym, interval) for sym in unique_syms]
        )
        for sym, series in zip(unique_syms, fetched):
            if series:
                leg_series_by_sym[sym] = series

    candles: list[dict[str, Any]] = []
    source = "simulated"

    if unique_syms and all(sym in leg_series_by_sym and leg_series_by_sym[sym] for sym in unique_syms):
        by_sym_ts: dict[str, dict[int, dict[str, Any]]] = {
            sym: {int(c["ts"]): c for c in leg_series_by_sym[sym]} for sym in unique_syms
        }
        all_ts = sorted({ts for m in by_sym_ts.values() for ts in m.keys()})
        # Start only once every leg has at least one bar so deep wings don't distort earlier prices
        first_valid_ts = max(min(m.keys()) for m in by_sym_ts.values())
        valid_ts = [ts for ts in all_ts if ts >= first_valid_ts]

        last_known: dict[str, dict[str, Any]] = {}
        for ts in valid_ts[-int(cfg["count"]):]:
            o_sum = price_offset
            c_sum = price_offset
            h_sum = price_offset
            l_sum = price_offset
            vol_sum = 0
            time_str = None
            bar_leg_prices: list[float] = []
            complete = True
            for leg in legs:
                sym = str(leg.get("symbol") or "").strip().upper()
                bar = by_sym_ts.get(sym, {}).get(ts) or last_known.get(sym)
                if bar is None:
                    complete = False
                    break
                if sym in by_sym_ts and ts in by_sym_ts[sym]:
                    last_known[sym] = bar
                if time_str is None:
                    time_str = bar["time"]
                bar_leg_prices.append(round(float(bar["close"]), 2))
                sq = float(leg.get("signed_qty") or 0.0)
                w = sq if is_time_spread else -sq
                o_sum += w * float(bar["open"])
                c_sum += w * float(bar["close"])
                h_sum += w * float(bar["high"])
                l_sum += w * float(bar["low"])
                vol_sum += int(abs(sq) * float(bar.get("volume") or 0))
            if not complete or time_str is None:
                continue
            if abs_price:
                o_val, c_val = round(abs(o_sum), 2), round(abs(c_sum), 2)
                hi_cand, lo_cand = round(abs(h_sum), 2), round(abs(l_sum), 2)
            else:
                o_val, c_val = round(o_sum, 2), round(c_sum, 2)
                hi_cand, lo_cand = round(h_sum, 2), round(l_sum, 2)
            candles.append(
                {
                    "ts": ts,
                    "time": time_str,
                    "open": o_val,
                    "high": round(max(o_val, c_val, hi_cand, lo_cand), 2),
                    "low": round(min(o_val, c_val, hi_cand, lo_cand), 2),
                    "close": c_val,
                    "leg1": bar_leg_prices[0] if bar_leg_prices else 0.0,
                    "leg_prices": bar_leg_prices,
                    "volume": max(0, vol_sum),
                }
            )
        if len(candles) >= 3:
            source = "fyers"
        else:
            candles = []

    live_leg_prices = [round(float(l.get("ltp") or 0.0), 2) for l in legs]
    leg1_live = live_leg_prices[0] if live_leg_prices else 0.0
    leg1_label = (
        f"{legs[0].get('strike', '')} {legs[0].get('option_type', '')}".strip()
        if legs
        else "1st Leg"
    )

    if not candles:
        leg_scale = sum(abs(float(l.get("signed_qty") or 1)) * float(l.get("ltp") or 0.0) for l in legs) * 0.15
        candles = _synth_strategy_ohlcv(
            strategy_id,
            float(live_net_price),
            leg_scale,
            interval,
            leg1_target=leg1_live,
            leg_targets=live_leg_prices,
        )

    if candles:
        live_val = round(float(live_net_price), 2)
        candles[-1]["close"] = live_val
        candles[-1]["high"] = round(max(float(candles[-1]["high"]), live_val), 2)
        candles[-1]["low"] = round(min(float(candles[-1]["low"]), live_val), 2)
        if leg1_live > 0:
            candles[-1]["leg1"] = leg1_live
        if any(p > 0 for p in live_leg_prices):
            candles[-1]["leg_prices"] = live_leg_prices

    last_c = candles[-1]
    prev_c = candles[-2] if len(candles) >= 2 else last_c
    chg = round(last_c["close"] - prev_c["close"], 2)
    denom = abs(prev_c["close"]) if abs(prev_c["close"]) >= 0.05 else 0.0
    chg_pct = round((chg / denom) * 100.0, 2) if denom else 0.0

    return {
        "symbol": strategy_id,
        "label": strategy_label,
        "kind": "STRATEGY",
        "interval": interval,
        "source": source,
        "allow_negative": True,
        "last": last_c["close"],
        "change": chg,
        "change_pct": chg_pct,
        "leg1_label": leg1_label,
        "first_leg_ltp": leg1_live,
        "legs": legs,
        "candles": candles,
    }
