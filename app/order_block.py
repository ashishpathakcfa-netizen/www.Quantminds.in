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
