"""Institutional Order-Block Detector & Live Session Money Flow (In/Out) Analytics Engine."""

from __future__ import annotations

from typing import Any

from app.watchlist import resolve_future_symbol


def order_block_universe() -> list[dict[str, str]]:
    """Return curated liquid Indices, Futures, and NSE Equities for live money-flow scanning."""
    return [
        {"symbol": "NSE:NIFTY50-INDEX", "label": "NIFTY"},
        {"symbol": "NSE:NIFTYBANK-INDEX", "label": "BANKNIFTY"},
        {"symbol": "BSE:SENSEX-INDEX", "label": "SENSEX"},
        {"symbol": resolve_future_symbol("NIFTY"), "label": "NIFTY FUT"},
        {"symbol": resolve_future_symbol("BANKNIFTY"), "label": "BANKNIFTY FUT"},
        {"symbol": "NSE:RELIANCE-EQ", "label": "RELIANCE"},
        {"symbol": "NSE:HDFCBANK-EQ", "label": "HDFCBANK"},
        {"symbol": "NSE:ICICIBANK-EQ", "label": "ICICIBANK"},
        {"symbol": "NSE:INFY-EQ", "label": "INFY"},
        {"symbol": "NSE:TCS-EQ", "label": "TCS"},
        {"symbol": "NSE:SBIN-EQ", "label": "SBIN"},
        {"symbol": "NSE:LT-EQ", "label": "LT"},
        {"symbol": "NSE:AXISBANK-EQ", "label": "AXISBANK"},
        {"symbol": "NSE:KOTAKBANK-EQ", "label": "KOTAKBANK"},
        {"symbol": "NSE:BHARTIARTL-EQ", "label": "BHARTIARTL"},
        {"symbol": "NSE:BAJFINANCE-EQ", "label": "BAJFINANCE"},
        {"symbol": "NSE:ADANIENT-EQ", "label": "ADANIENT"},
        {"symbol": "NSE:TITAN-EQ", "label": "TITAN"},
        {"symbol": "NSE:TATAMOTORS-EQ", "label": "TATAMOTORS"},
        {"symbol": "NSE:SUNPHARMA-EQ", "label": "SUNPHARMA"},
        {"symbol": "NSE:MARUTI-EQ", "label": "MARUTI"},
        {"symbol": "NSE:TRENT-EQ", "label": "TRENT"},
    ]


def _calc_mfi(candles: list[dict[str, Any]], period: int = 14) -> float:
    if len(candles) < 2:
        return 50.0
    pos_flow = 0.0
    neg_flow = 0.0
    start = max(1, len(candles) - period)
    for i in range(start, len(candles)):
        cur = candles[i]
        prev = candles[i - 1]
        tp_cur = (float(cur["high"]) + float(cur["low"]) + float(cur["close"])) / 3.0
        tp_prev = (float(prev["high"]) + float(prev["low"]) + float(prev["close"])) / 3.0
        raw_mf = tp_cur * max(1.0, float(cur.get("volume") or 1.0))
        if tp_cur >= tp_prev:
            pos_flow += raw_mf
        else:
            neg_flow += raw_mf
    if neg_flow <= 1e-9:
        return 92.0 if pos_flow > 0 else 50.0
    mr = pos_flow / neg_flow
    return round(100.0 - (100.0 / (1.0 + mr)), 1)


def build_money_flow_scanner(quotes: dict[str, dict[str, float]]) -> dict[str, Any]:
    """Rank instruments by real-time intraday Money Flow IN (accumulation) vs OUT (distribution)."""
    rows: list[dict[str, Any]] = []
    inflow_total = 0.0
    outflow_total = 0.0

    for item in order_block_universe():
        sym = item["symbol"]
        q = quotes.get(sym)
        if not q or float(q.get("ltp") or 0.0) <= 0:
            continue
        ltp = float(q["ltp"])
        lo = float(q.get("low") or ltp)
        hi = float(q.get("high") or ltp)
        chg_pct = float(q.get("change_pct") or 0.0)
        rng = max(1e-6, hi - lo)
        # Intraday Closing Location Value (-1 at day low -> +1 at day high)
        clv = ((ltp - lo) - (hi - ltp)) / rng if hi > lo else (0.35 if chg_pct >= 0 else -0.35)
        clv = max(-1.0, min(1.0, clv))
        # Combine intraday candle range location (55%) + net directional % impulse (45%)
        pct_component = max(-1.0, min(1.0, chg_pct / 2.2))
        flow_score = round((clv * 0.55 + pct_component * 0.45) * 100.0, 1)

        if flow_score >= 30:
            bias = "STRONG IN"
        elif flow_score >= 8:
            bias = "MONEY IN"
        elif flow_score <= -30:
            bias = "STRONG OUT"
        elif flow_score <= -8:
            bias = "MONEY OUT"
        else:
            bias = "NEUTRAL"

        if flow_score >= 0:
            inflow_total += max(1.0, flow_score)
        else:
            outflow_total += max(1.0, abs(flow_score))

        rows.append(
            {
                "symbol": sym,
                "label": item["label"],
                "ltp": round(ltp, 2),
                "change_pct": round(chg_pct, 2),
                "day_pos_pct": round((clv + 1.0) * 50.0, 1),
                "flow_score": flow_score,
                "bias": bias,
            }
        )

    tot = max(1.0, inflow_total + outflow_total)
    inflow_pct = round((inflow_total / tot) * 100.0, 1)
    outflow_pct = round(100.0 - inflow_pct, 1)

    inflows = sorted([r for r in rows if r["flow_score"] >= 0], key=lambda x: x["flow_score"], reverse=True)
    outflows = sorted([r for r in rows if r["flow_score"] < 0], key=lambda x: x["flow_score"])
    return {
        "inflow_pct": inflow_pct,
        "outflow_pct": outflow_pct,
        "scanned_count": len(rows),
        "inflows": inflows[:12],
        "outflows": outflows[:12],
    }


def compute_order_block_analysis(
    symbol: str,
    label: str,
    interval: str,
    candles: list[dict[str, Any]],
    quotes: dict[str, dict[str, float]] | None = None,
) -> dict[str, Any]:
    """Detect institutional Demand/Supply Order Blocks and bar-by-bar Session Money Flow."""
    series = [dict(c) for c in (candles or [])[-85:]]
    if len(series) < 5:
        return {
            "symbol": symbol,
            "label": label,
            "interval": interval,
            "spot": 0.0,
            "change_pct": 0.0,
            "vwap": 0.0,
            "mfi": 50.0,
            "cmf": 0.0,
            "inflow_pct": 50.0,
            "outflow_pct": 50.0,
            "net_flow_cr": 0.0,
            "session_bias": "NEUTRAL",
            "candles": [],
            "vwap_series": [],
            "flow_bars": [],
            "blocks": [],
            "nearest_demand": None,
            "nearest_supply": None,
            "scanner": build_money_flow_scanner(quotes or {}),
        }

    # Compute Session VWAP + per-bar Institutional Money Flow In/Out
    cum_pv = 0.0
    cum_vol = 0.0
    vwap_series: list[float] = []
    flow_bars: list[dict[str, Any]] = []
    bodies: list[float] = []
    vols: list[float] = []
    inflow_raw = 0.0
    outflow_raw = 0.0

    for c in series:
        o = float(c["open"])
        h = float(c["high"])
        l = float(c["low"])
        cl = float(c["close"])
        v = max(100.0, float(c.get("volume") or 1000.0))
        bodies.append(abs(cl - o))
        vols.append(v)

        tp = (h + l + cl) / 3.0
        cum_pv += tp * v
        cum_vol += v
        vwap_series.append(round(cum_pv / max(1.0, cum_vol), 2))

        rng = max(1e-6, h - l)
        clv = ((cl - l) - (h - cl)) / rng
        signed_vol = clv * v
        # Normalize turnover into readable ₹ Cr proxy when high volume, else scaled units
        money_cr = (signed_vol * tp) / 1e7
        if signed_vol >= 0:
            inflow_raw += signed_vol
        else:
            outflow_raw += abs(signed_vol)

        flow_bars.append(
            {
                "time": c["time"],
                "signed_vol": round(signed_vol, 1),
                "money_cr": round(money_cr, 2),
                "is_inflow": signed_vol >= 0,
            }
        )

    avg_body = max(1e-6, sum(bodies) / len(bodies))
    avg_vol = max(1.0, sum(vols) / len(vols))
    spot = float(series[-1]["close"])
    first_open = float(series[0]["open"])
    chg_pct = round(((spot - first_open) / first_open) * 100.0, 2) if first_open > 0 else 0.0
    if quotes and symbol in quotes and float(quotes[symbol].get("ltp") or 0) > 0:
        spot = float(quotes[symbol]["ltp"])
        chg_pct = float(quotes[symbol].get("change_pct") or chg_pct)

    mfi = _calc_mfi(series, 14)
    total_abs_mf = max(1e-6, inflow_raw + outflow_raw)
    cmf = round((inflow_raw - outflow_raw) / total_abs_mf, 3)
    inflow_pct = round((inflow_raw / total_abs_mf) * 100.0, 1)
    outflow_pct = round(100.0 - inflow_pct, 1)
    net_flow_cr = round(sum(fb["money_cr"] for fb in flow_bars), 2)

    if cmf >= 0.14 or mfi >= 62:
        session_bias = "MONEY INFLOW (ACCUMULATION)"
    elif cmf <= -0.14 or mfi <= 38:
        session_bias = "MONEY OUTFLOW (DISTRIBUTION)"
    else:
        session_bias = "BALANCED FLOW"

    # Detect institutional Order Blocks (last opposite candle before impulsive displacement)
    blocks: list[dict[str, Any]] = []
    n = len(series)
    for i in range(1, n - 2):
        b0 = series[i]
        b1 = series[i + 1]
        o0, h0, l0, c0 = float(b0["open"]), float(b0["high"]), float(b0["low"]), float(b0["close"])
        o1, h1, l1, c1 = float(b1["open"]), float(b1["high"]), float(b1["low"]), float(b1["close"])
        v1 = max(1.0, float(b1.get("volume") or avg_vol))
        body1 = abs(c1 - o1)
        vol_ratio = round(v1 / avg_vol, 2)

        # Bullish Demand Order Block: Bearish base candle -> Strong bullish engulfing/displacement break above base high
        is_bull_ob = (
            c0 <= o0
            and c1 > o1
            and c1 > h0
            and body1 >= avg_body * 1.15
            and v1 >= avg_vol * 0.95
        )
        # Bearish Supply Order Block: Bullish base candle -> Strong bearish displacement break below base low
        is_bear_ob = (
            c0 >= o0
            and c1 < o1
            and c1 < l0
            and body1 >= avg_body * 1.15
            and v1 >= avg_vol * 0.95
        )

        if not (is_bull_ob or is_bear_ob):
            continue

        ob_type = "DEMAND" if is_bull_ob else "SUPPLY"
        z_low = round(min(l0, o0, c0), 2) if is_bull_ob else round(min(o0, c0), 2)
        z_high = round(max(o0, c0), 2) if is_bull_ob else round(max(h0, o0, c0), 2)
        if z_high <= z_low:
            z_low = round(l0, 2)
            z_high = round(h0, 2)

        # Check mitigation on subsequent bars [i+2 .. n-1]
        status = "FRESH"
        if z_low <= spot <= z_high:
            status = "TESTING"
        else:
            for j in range(i + 2, n):
                bj = series[j]
                if is_bull_ob:
                    if float(bj["close"]) < z_low:
                        status = "BREACHED"
                        break
                    if float(bj["low"]) <= z_high:
                        status = "TESTED"
                else:
                    if float(bj["close"]) > z_high:
                        status = "BREACHED"
                        break
                    if float(bj["high"]) >= z_low:
                        status = "TESTED"

        disp_pct = round(((c1 - o1) / max(1e-6, o1)) * 100.0, 2)
        score = min(99, max(52, int(round(50 + (body1 / avg_body) * 14 + vol_ratio * 12))))
        mid = (z_low + z_high) * 0.5
        dist_pct = round(((mid - spot) / max(1e-6, spot)) * 100.0, 2)

        blocks.append(
            {
                "id": f"ob-{i}",
                "idx": i,
                "time": b0["time"],
                "type": ob_type,
                "zone_low": z_low,
                "zone_high": z_high,
                "disp_pct": disp_pct,
                "vol_ratio": vol_ratio,
                "flow_score": score,
                "status": status,
                "dist_pct": dist_pct,
            }
        )

    # Fallback: if strong trend had no strict OB, pick strongest structural absorption/displacement bar
    if not blocks and n >= 8:
        best_i = max(range(1, n - 1), key=lambda k: abs(series[k + 1]["close"] - series[k + 1]["open"]) * max(1.0, float(series[k + 1].get("volume") or 1.0)))
        b0 = series[best_i]
        b1 = series[best_i + 1]
        is_bull = float(b1["close"]) >= float(b1["open"])
        z_low = round(float(b0["low"]), 2)
        z_high = round(float(b0["high"]), 2)
        blocks.append(
            {
                "id": f"ob-{best_i}",
                "idx": best_i,
                "time": b0["time"],
                "type": "DEMAND" if is_bull else "SUPPLY",
                "zone_low": z_low,
                "zone_high": z_high,
                "disp_pct": round(((float(b1["close"]) - float(b1["open"])) / max(1e-6, float(b1["open"]))) * 100.0, 2),
                "vol_ratio": round(float(b1.get("volume") or avg_vol) / avg_vol, 2),
                "flow_score": 68,
                "status": "TESTING" if z_low <= spot <= z_high else "FRESH",
                "dist_pct": round((((z_low + z_high) * 0.5 - spot) / max(1e-6, spot)) * 100.0, 2),
            }
        )

    # Keep most recent/relevant 12 Order Blocks (unbreached prioritized, newest first)
    blocks.sort(key=lambda b: (0 if b["status"] != "BREACHED" else 1, -b["idx"]))
    top_blocks = blocks[:12]

    active_demand = [b for b in top_blocks if b["type"] == "DEMAND" and b["status"] != "BREACHED"]
    active_supply = [b for b in top_blocks if b["type"] == "SUPPLY" and b["status"] != "BREACHED"]
    nearest_demand = min(active_demand, key=lambda b: abs(b["dist_pct"])) if active_demand else None
    nearest_supply = min(active_supply, key=lambda b: abs(b["dist_pct"])) if active_supply else None

    return {
        "symbol": symbol,
        "label": label,
        "interval": interval,
        "spot": round(spot, 2),
        "change_pct": round(chg_pct, 2),
        "vwap": vwap_series[-1] if vwap_series else round(spot, 2),
        "mfi": mfi,
        "cmf": cmf,
        "inflow_pct": inflow_pct,
        "outflow_pct": outflow_pct,
        "net_flow_cr": net_flow_cr,
        "session_bias": session_bias,
        "candles": series,
        "vwap_series": vwap_series,
        "flow_bars": flow_bars,
        "blocks": top_blocks,
        "nearest_demand": nearest_demand,
        "nearest_supply": nearest_supply,
        "scanner": build_money_flow_scanner(quotes or {}),
    }
