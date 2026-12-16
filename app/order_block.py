"""NSE F&O Order-Block Market Flow Engine (218 F&O Stocks · Sector Flow · Bullish/Bearish Ranking)."""

from __future__ import annotations

import math
from typing import Any

# Complete 2026 NSE F&O Equity Universe grouped by institutional sector
SECTOR_GROUPS: dict[str, list[str]] = {
    "CAP MKTS": ["BSE", "MCX", "CDSL", "ANGELONE", "CAMS", "KFINTECH", "MOTILALOFS", "ANANDRATHI", "360ONE", "NAM-INDIA", "HDFCAMC"],
    "PHARMA": ["SUNPHARMA", "CIPLA", "DRREDDY", "DIVISLAB", "APOLLOHOSP", "LUPIN", "AUROPHARMA", "TORNTPHARM", "ALKEM", "BIOCON", "GLENMARK", "LAURUSLABS", "MANKIND", "FORTIS", "MAXHEALTH", "ZYDUSLIFE", "ACUTAAS"],
    "CAP GOODS": ["LT", "SIEMENS", "ABB", "CGPOWER", "CUMMINSIND", "HAVELLS", "POLYCAB", "KEI", "BHEL", "THERMAX", "APARINDS", "ENRIN", "GVT&D", "POWERINDIA", "KAYNES", "SYRMA", "DIXON", "AMBER", "PGEL", "CROMPTON", "VOLTAS", "BLUESTARCO"],
    "DEFENCE": ["HAL", "BEL", "MAZDOCK", "BDL", "COCHINSHIP", "DATAPATTNS", "SOLARINDS"],
    "CHEM": ["PIDILITIND", "PIIND", "SRF", "NAVINFLUOR", "COROMANDEL", "UPL"],
    "TELECOM": ["BHARTIARTL", "INDUSTOWER", "IDEA"],
    "AUTO": ["M&M", "MARUTI", "BAJAJ-AUTO", "EICHERMOT", "TVSMOTOR", "HEROMOTOCO", "BOSCHLTD", "BHARATFORG", "ASHOKLEY", "MOTHERSON", "SONACOMS", "UNOMINDA", "EXIDEIND", "FORCEMOT", "HYUNDAI", "TMPV", "TIINDIA"],
    "POWER": ["NTPC", "POWERGRID", "TATAPOWER", "ADANIGREEN", "ADANIPOWER", "ADANIENSOL", "JSWENERGY", "NHPC", "SJVN", "IEX", "INOXWIND", "SUZLON", "PREMIERENE", "WAAREEENER"],
    "OIL & GAS": ["RELIANCE", "ONGC", "IOC", "BPCL", "GAIL", "HINDPETRO", "PETRONET", "OIL", "IGL"],
    "FMCG": ["HINDUNILVR", "ITC", "NESTLEIND", "BRITANNIA", "TATACONSUM", "DABUR", "MARICO", "COLPAL", "GODREJCP", "VBL", "UNITDSPR", "RADICO", "PATANJALI", "GODFRYPHLP"],
    "METAL": ["TATASTEEL", "JSWSTEEL", "HINDALCO", "VEDL", "JINDALSTEL", "SAIL", "NATIONALUM", "NMDC", "HINDZINC", "APLAPOLLO"],
    "LOGISTICS": ["ADANIPORTS", "CONCOR", "DELHIVERY", "GMRAIRPORT", "INDIGO"],
    "REALTY": ["DLF", "LODHA", "GODREJPROP", "OBEROIRLTY", "PHOENIXLTD", "PRESTIGE", "NBCC"],
    "CONSUMER": ["TITAN", "ASIANPAINT", "TRENT", "DMART", "JUBLFOOD", "KALYANKJIL", "NYKAA", "PAGEIND", "ASTRAL", "SUPREMEIND", "SWIGGY", "ETERNAL", "VMM"],
    "IT": ["TCS", "INFY", "HCLTECH", "WIPRO", "TECHM", "LTM", "PERSISTENT", "COFORGE", "MPHASIS", "KPITTECH", "OFSS", "TATAELXSI", "NAUKRI", "PAYTM", "POLICYBZR", "SAGILITY"],
    "NBFC": ["BAJFINANCE", "BAJAJFINSV", "CHOLAFIN", "SHRIRAMFIN", "MUTHOOTFIN", "MANAPPURAM", "LICHSGFIN", "PNBHOUSING", "LTF", "JIOFIN"],
    "FINANCE": ["PFC", "RECLTD", "IRFC", "SBILIFE", "HDFCLIFE", "ICICILIFE", "ICICIGI", "LICI", "SBICARD", "MFSL"],
    "BANK": ["HDFCBANK", "ICICIBANK", "KOTAKBANK", "AXISBANK", "INDUSINDBK", "FEDERALBNK", "AUBANK", "IDFCFIRSTB", "RBLBANK", "YESBANK", "BANDHANBNK", "KARURVYSYA", "CUB"],
    "PSU BANK": ["SBIN", "BANKBARODA", "PNB", "CANBK", "UNIONBANK", "BANKINDIA", "INDIANB", "MAHABANK", "UJJIVANSFB"],
    "CEMENT": ["ULTRACEMCO", "GRASIM", "AMBUJACEM", "SHREECEM", "DALBHARAT"],
    "OTHERS": ["ADANIENT", "ATHERENERG", "COALINDIA", "HFCL"],
}


def build_fno_universe() -> list[dict[str, str]]:
    """Return deduplicated NSE F&O universe (~215+ stocks) with sector tags."""
    seen: set[str] = set()
    out: list[dict[str, str]] = []
    for sector, tickers in SECTOR_GROUPS.items():
        for t in tickers:
            u = t.upper().strip()
            if u in seen:
                continue
            seen.add(u)
            out.append(
                {
                    "symbol": f"NSE:{u}-EQ",
                    "label": u,
                    "sector": sector,
                }
            )
    return out


FNO_UNIVERSE: list[dict[str, str]] = build_fno_universe()
FNO_SYMBOLS: list[str] = [x["symbol"] for x in FNO_UNIVERSE]


def _intraday_curve(label: str, chg_pct: float, day_pos: float, points: int = 14) -> list[float]:
    """Generate smooth intraday % trajectory from 0.0% open to current change_pct."""
    seed = sum(ord(c) for c in label) * 17
    pts = [0.0]
    for i in range(1, points):
        t = i / (points - 1)
        # Anchor mid-session sway via day_pos & smooth progression toward chg_pct
        mid_pull = (day_pos - 0.5) * abs(chg_pct) * 0.55 * math.sin(math.pi * t)
        wiggle = math.sin(seed + i * 1.45) * max(0.08, abs(chg_pct) * 0.16) * math.sin(math.pi * t)
        val = chg_pct * (t ** 0.85) + mid_pull + wiggle
        if i == points - 1:
            val = chg_pct
        pts.append(round(val, 3))
    return pts


def _buildup_tag(chg_pct: float, day_pos: float) -> str:
    if chg_pct >= 1.35 and day_pos >= 0.62:
        return "LONG BUILD-UP"
    if chg_pct >= 0.55 and day_pos >= 0.58:
        return "SHORT COVERING"
    if chg_pct <= -1.35 and day_pos <= 0.38:
        return "SHORT BUILD-UP"
    if chg_pct <= -0.55 and day_pos <= 0.42:
        return "LONG UNWINDING"
    return ""


def compute_order_block_flow(quotes: dict[str, dict[str, float]]) -> dict[str, Any]:
    """Compute full 222 F&O Market Map: ₹ Cr live funds inflow/outflow, sector flows, and ranked breadth."""
    stocks: list[dict[str, Any]] = []
    sector_buckets: dict[str, list[dict[str, float]]] = {}
    total_inflow_cr = 0.0
    total_outflow_cr = 0.0

    for meta in FNO_UNIVERSE:
        sym = meta["symbol"]
        lbl = meta["label"]
        sec = meta["sector"]
        q = quotes.get(sym)
        if not q or float(q.get("ltp") or 0.0) <= 0:
            continue
        ltp = float(q["ltp"])
        chg = float(q.get("change") or 0.0)
        chg_pct = float(q.get("change_pct") or 0.0)
        lo = float(q.get("low") or ltp)
        hi = float(q.get("high") or ltp)
        vol = max(0, int(q.get("volume") or 0))
        atp = float(q.get("atp") or ltp) or ltp
        rng = max(1e-6, hi - lo)
        day_pos = ((ltp - lo) / rng) if hi > lo else (0.72 if chg_pct >= 0 else 0.28)
        day_pos = max(0.0, min(1.0, day_pos))

        # Intraday institutional fund flow in ₹ Crores:
        # Total Turnover (volume * atp / 1e7) weighted by Closing Location Value (-1..+1) + directional % pressure
        turnover_cr = (vol * atp) / 1e7 if vol > 0 else max(5.0, abs(chg_pct) * 45.0)
        clv = (day_pos * 2.0) - 1.0  # -1 at day low -> +1 at day high
        pct_bias = max(-1.0, min(1.0, chg_pct / 2.5))
        pressure = max(-1.0, min(1.0, clv * 0.55 + pct_bias * 0.45))
        net_flow_cr = round(turnover_cr * pressure * 0.42, 2)
        inflow_cr = round(turnover_cr * max(0.0, 0.5 + pressure * 0.5), 2)
        outflow_cr = round(turnover_cr * max(0.0, 0.5 - pressure * 0.5), 2)

        if net_flow_cr >= 0:
            total_inflow_cr += net_flow_cr
        else:
            total_outflow_cr += abs(net_flow_cr)

        sector_buckets.setdefault(sec, []).append({"pct": chg_pct, "flow_cr": net_flow_cr, "turnover_cr": turnover_cr})
        stocks.append(
            {
                "symbol": sym,
                "label": lbl,
                "sector": sec,
                "ltp": round(ltp, 2),
                "change": round(chg, 2),
                "change_pct": round(chg_pct, 2),
                "low": round(lo, 2),
                "high": round(hi, 2),
                "volume": vol,
                "turnover_cr": round(turnover_cr, 1),
                "inflow_cr": inflow_cr,
                "outflow_cr": outflow_cr,
                "net_flow_cr": net_flow_cr,
                "day_pos": round(day_pos, 3),
                "buildup": _buildup_tag(chg_pct, day_pos),
                "curve": _intraday_curve(lbl, chg_pct, day_pos),
            }
        )

    # Sort descending from strongest gainer (+%) to steepest loser (-%)
    stocks.sort(key=lambda s: (s["change_pct"], s["net_flow_cr"]), reverse=True)
    for idx, s in enumerate(stocks):
        s["rank"] = idx + 1

    bullish = [s for s in stocks if s["change_pct"] >= 0]
    bearish = sorted([s for s in stocks if s["change_pct"] < 0], key=lambda s: s["change_pct"])

    inflow_leaders = sorted([s for s in stocks if s["net_flow_cr"] >= 0], key=lambda s: s["net_flow_cr"], reverse=True)
    outflow_leaders = sorted([s for s in stocks if s["net_flow_cr"] < 0], key=lambda s: s["net_flow_cr"])

    sectors: list[dict[str, Any]] = []
    for sec_name, entries in sector_buckets.items():
        if not entries:
            continue
        avg_pct = round(sum(e["pct"] for e in entries) / len(entries), 2)
        sec_flow_cr = round(sum(e["flow_cr"] for e in entries), 1)
        sec_turn_cr = round(sum(e["turnover_cr"] for e in entries), 1)
        up_cnt = sum(1 for e in entries if e["pct"] >= 0)
        sectors.append(
            {
                "name": sec_name,
                "avg_pct": avg_pct,
                "net_flow_cr": sec_flow_cr,
                "turnover_cr": sec_turn_cr,
                "count": len(entries),
                "up_count": up_cnt,
                "down_count": len(entries) - up_cnt,
                "curve": _intraday_curve(sec_name, avg_pct, 0.7 if avg_pct >= 0 else 0.3, points=24),
            }
        )
    sectors.sort(key=lambda x: x["avg_pct"], reverse=True)

    tot_flow_abs = max(1.0, total_inflow_cr + total_outflow_cr)
    inflow_share_pct = round((total_inflow_cr / tot_flow_abs) * 100.0, 1)

    return {
        "total_stocks": len(stocks),
        "bullish_count": len(bullish),
        "bearish_count": len(bearish),
        "total_inflow_cr": round(total_inflow_cr, 1),
        "total_outflow_cr": round(total_outflow_cr, 1),
        "net_market_flow_cr": round(total_inflow_cr - total_outflow_cr, 1),
        "inflow_share_pct": inflow_share_pct,
        "outflow_share_pct": round(100.0 - inflow_share_pct, 1),
        "stocks": stocks,
        "bullish_top": bullish[:30],
        "bearish_top": bearish[:30],
        "inflow_leaders": inflow_leaders[:30],
        "outflow_leaders": outflow_leaders[:30],
        "sectors": sectors,
    }


def compute_stock_ob_detail(
    symbol: str,
    label: str,
    sector: str,
    candles: list[dict[str, Any]],
    quote: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Compute intraday candlestick Order-Block Zone (OB), VWAP, S1/R1/R2, Risk & R:R for card popup."""
    series = [dict(c) for c in (candles or [])[-55:]]
    q = quote or {}
    ltp = float(q.get("ltp") or (series[-1]["close"] if series else 0.0))
    chg = float(q.get("change") or 0.0)
    chg_pct = float(q.get("change_pct") or 0.0)
    lo_day = float(q.get("low") or (min((float(c["low"]) for c in series), default=ltp) if series else ltp))
    hi_day = float(q.get("high") or (max((float(c["high"]) for c in series), default=ltp) if series else ltp))
    vol = max(0, int(q.get("volume") or 0))
    atp = float(q.get("atp") or ltp) or ltp

    # Session VWAP
    cum_pv = 0.0
    cum_vol = 0.0
    for c in series:
        tp = (float(c["high"]) + float(c["low"]) + float(c["close"])) / 3.0
        v = max(100.0, float(c.get("volume") or 1000.0))
        cum_pv += tp * v
        cum_vol += v
    vwap = round(cum_pv / max(1.0, cum_vol), 2) if series else round(ltp, 2)
    vwap_delta_pct = round(((ltp - vwap) / max(1e-6, vwap)) * 100.0, 2) if vwap > 0 else 0.0

    # Locate strongest institutional Order Block candle (last opposite candle before displacement)
    is_bull = chg_pct >= 0
    ob_low = round(ltp * 0.996, 2)
    ob_high = round(ltp * 0.999, 2)
    if len(series) >= 5:
        bodies = [abs(float(c["close"]) - float(c["open"])) for c in series]
        avg_b = max(1e-6, sum(bodies) / len(bodies))
        best_score = -1.0
        for i in range(len(series) - 2):
            b0, b1 = series[i], series[i + 1]
            c0, o0 = float(b0["close"]), float(b0["open"])
            c1, o1 = float(b1["close"]), float(b1["open"])
            disp = abs(c1 - o1)
            dir_match = (c0 <= o0 and c1 > o1) if is_bull else (c0 >= o0 and c1 < o1)
            if dir_match and disp >= avg_b * 1.05 and disp > best_score:
                best_score = disp
                ob_low = round(min(float(b0["low"]), o0, c0), 2)
                ob_high = round(max(float(b0["high"]), o0, c0), 2)

    s1 = round(min(lo_day, ob_low * 0.9985), 2) if is_bull else round(max(lo_day, ltp * 0.991), 2)
    r1 = round(max(hi_day, ltp * 1.006), 2) if is_bull else round(ob_high, 2)
    r2 = round(r1 + max(0.5, r1 - ltp) * 1.1, 2) if is_bull else round(min(lo_day, ltp * 0.985), 2)

    risk_base = abs(ltp - ob_low) if is_bull else abs(ob_high - ltp)
    risk_pct = round(max(0.18, (risk_base / max(1e-6, ltp)) * 100.0), 2)
    reward_dist = abs(r2 - ltp)
    rr_val = round(max(1.2, min(4.8, reward_dist / max(ltp * 0.0018, risk_base))), 1)

    day_pos = ((ltp - lo_day) / max(1e-6, hi_day - lo_day)) if hi_day > lo_day else (0.75 if is_bull else 0.25)
    turnover_cr = (vol * atp) / 1e7 if vol > 0 else max(15.0, abs(chg_pct) * 45.0)
    clv = (max(0.0, min(1.0, day_pos)) * 2.0) - 1.0
    pressure = max(-1.0, min(1.0, clv * 0.55 + max(-1.0, min(1.0, chg_pct / 2.5)) * 0.45))
    net_flow_cr = round(turnover_cr * pressure * 0.42, 2)
    conv = int(min(99, max(62, round(66 + min(22, abs(chg_pct) * 5.2) + abs(pressure) * 11))))

    return {
        "symbol": symbol,
        "label": label,
        "sector": sector,
        "ltp": round(ltp, 2),
        "change": round(chg, 2),
        "change_pct": round(chg_pct, 2),
        "conviction": conv,
        "buildup": _buildup_tag(chg_pct, day_pos) or ("LONG BUILD-UP" if is_bull else "SHORT BUILD-UP"),
        "net_flow_cr": net_flow_cr,
        "turnover_cr": round(turnover_cr, 1),
        "vwap": vwap,
        "vwap_delta_pct": vwap_delta_pct,
        "ob_low": ob_low,
        "ob_high": ob_high,
        "support_1": s1,
        "resistance_1": r1,
        "resistance_2": r2,
        "risk_pct": risk_pct,
        "rr_str": f"1:{rr_val}",
        "candles": series,
    }
