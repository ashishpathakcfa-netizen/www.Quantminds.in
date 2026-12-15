"""NSE Sector Scope: constituent stocks, live quotes, Treemap weights, and Up/Down breadth."""

from __future__ import annotations

import random
from typing import Any

SECTORS_CATALOG: dict[str, list[dict[str, Any]]] = {
    "PHARMA": [
        {"symbol": "NSE:GLENMARK-EQ", "label": "GLENMARK", "base": 1545.0, "init_pct": 4.25},
        {"symbol": "NSE:SUNPHARMA-EQ", "label": "SUNPHARMA", "base": 1812.0, "init_pct": 3.40},
        {"symbol": "NSE:LAURUSLABS-EQ", "label": "LAURUSLABS", "base": 585.0, "init_pct": 3.85},
        {"symbol": "NSE:BIOCON-EQ", "label": "BIOCON", "base": 362.0, "init_pct": 2.95},
        {"symbol": "NSE:CIPLA-EQ", "label": "CIPLA", "base": 1488.0, "init_pct": 2.40},
        {"symbol": "NSE:DRREDDY-EQ", "label": "DRREDDY", "base": 1275.0, "init_pct": 2.10},
        {"symbol": "NSE:ZYDUSLIFE-EQ", "label": "ZYDUSLIFE", "base": 995.0, "init_pct": 1.85},
        {"symbol": "NSE:AUROPHARMA-EQ", "label": "AUROPHARMA", "base": 1245.0, "init_pct": 1.65},
        {"symbol": "NSE:MANKIND-EQ", "label": "MANKIND", "base": 2680.0, "init_pct": 1.45},
        {"symbol": "NSE:TORNTPHARM-EQ", "label": "TORNTPHARM", "base": 3340.0, "init_pct": 1.15},
        {"symbol": "NSE:FORTIS-EQ", "label": "FORTIS", "base": 698.0, "init_pct": -1.42},
        {"symbol": "NSE:LUPIN-EQ", "label": "LUPIN", "base": 2120.0, "init_pct": -0.65},
    ],
    "AUTO": [
        {"symbol": "NSE:BHARATFORG-EQ", "label": "BHARATFORG", "base": 1325.0, "init_pct": 2.75},
        {"symbol": "NSE:EICHERMOT-EQ", "label": "EICHERMOT", "base": 4910.0, "init_pct": 2.40},
        {"symbol": "NSE:TVSMOTOR-EQ", "label": "TVSMOTOR", "base": 2480.0, "init_pct": 2.15},
        {"symbol": "NSE:UNOMINDA-EQ", "label": "UNOMINDA", "base": 1065.0, "init_pct": 1.95},
        {"symbol": "NSE:HEROMOTOCO-EQ", "label": "HEROMOTOCO", "base": 4620.0, "init_pct": 1.60},
        {"symbol": "NSE:SONACOMS-EQ", "label": "SONACOMS", "base": 642.0, "init_pct": 1.45},
        {"symbol": "NSE:BAJAJ-AUTO-EQ", "label": "BAJAJ-AUTO", "base": 9120.0, "init_pct": 1.25},
        {"symbol": "NSE:BOSCHLTD-EQ", "label": "BOSCHLTD", "base": 34800.0, "init_pct": 0.95},
        {"symbol": "NSE:MOTHERSON-EQ", "label": "MOTHERSON", "base": 164.0, "init_pct": 0.85},
        {"symbol": "NSE:HYUNDAI-EQ", "label": "HYUNDAI", "base": 1825.0, "init_pct": 0.70},
        {"symbol": "NSE:MARUTI-EQ", "label": "MARUTI", "base": 11420.0, "init_pct": 0.60},
        {"symbol": "NSE:TATAMOTORS-EQ", "label": "TATAMOTORS", "base": 798.0, "init_pct": 0.45},
    ],
    "IT": [
        {"symbol": "NSE:MPHASIS-EQ", "label": "MPHASIS", "base": 2980.0, "init_pct": 2.10},
        {"symbol": "NSE:NAUKRI-EQ", "label": "NAUKRI", "base": 8240.0, "init_pct": 1.75},
        {"symbol": "NSE:KPITTECH-EQ", "label": "KPITTECH", "base": 1465.0, "init_pct": 1.50},
        {"symbol": "NSE:PERSISTENT-EQ", "label": "PERSISTENT", "base": 6180.0, "init_pct": 1.40},
        {"symbol": "NSE:TECHM-EQ", "label": "TECHM", "base": 1745.0, "init_pct": 1.25},
        {"symbol": "NSE:TCS-EQ", "label": "TCS", "base": 4285.0, "init_pct": 0.90},
        {"symbol": "NSE:LTIM-EQ", "label": "LTIM", "base": 6120.0, "init_pct": 0.85},
        {"symbol": "NSE:HCLTECH-EQ", "label": "HCLTECH", "base": 1915.0, "init_pct": 0.75},
        {"symbol": "NSE:INFY-EQ", "label": "INFY", "base": 1942.0, "init_pct": -0.95},
        {"symbol": "NSE:CAMS-EQ", "label": "CAMS", "base": 4890.0, "init_pct": -1.35},
    ],
    "PSU BANK": [
        {"symbol": "NSE:UNIONBANK-EQ", "label": "UNIONBANK", "base": 124.0, "init_pct": 1.10},
        {"symbol": "NSE:BANKBARODA-EQ", "label": "BANKBARODA", "base": 248.0, "init_pct": 0.85},
        {"symbol": "NSE:BANKINDIA-EQ", "label": "BANKINDIA", "base": 106.0, "init_pct": 0.65},
        {"symbol": "NSE:INDIANB-EQ", "label": "INDIANB", "base": 568.0, "init_pct": 0.45},
        {"symbol": "NSE:CANBK-EQ", "label": "CANBK", "base": 104.0, "init_pct": -0.40},
        {"symbol": "NSE:SBIN-EQ", "label": "SBIN", "base": 842.0, "init_pct": -0.85},
    ],
    "METAL": [
        {"symbol": "NSE:VEDL-EQ", "label": "VEDL", "base": 472.0, "init_pct": 0.95},
        {"symbol": "NSE:HINDALCO-EQ", "label": "HINDALCO", "base": 654.0, "init_pct": 0.60},
        {"symbol": "NSE:NMDC-EQ", "label": "NMDC", "base": 234.0, "init_pct": 0.35},
        {"symbol": "NSE:JINDALSTEL-EQ", "label": "JINDALSTEL", "base": 945.0, "init_pct": -0.25},
        {"symbol": "NSE:JSWSTEEL-EQ", "label": "JSWSTEEL", "base": 978.0, "init_pct": -0.45},
        {"symbol": "NSE:TATASTEEL-EQ", "label": "TATASTEEL", "base": 146.8, "init_pct": -0.80},
    ],
    "FIN SERVICE": [
        {"symbol": "NSE:BAJFINANCE-EQ", "label": "BAJFINANCE", "base": 7120.0, "init_pct": 0.85},
        {"symbol": "NSE:JIOFIN-EQ", "label": "JIOFIN", "base": 328.0, "init_pct": 0.45},
        {"symbol": "NSE:CHOLAFIN-EQ", "label": "CHOLAFIN", "base": 1295.0, "init_pct": 0.25},
        {"symbol": "NSE:BAJAJFINSV-EQ", "label": "BAJAJFINSV", "base": 1665.0, "init_pct": -0.35},
        {"symbol": "NSE:SHRIRAMFIN-EQ", "label": "SHRIRAMFIN", "base": 3040.0, "init_pct": -0.55},
        {"symbol": "NSE:PFC-EQ", "label": "PFC", "base": 478.0, "init_pct": -0.85},
    ],
    "CEMENT": [
        {"symbol": "NSE:DALBHARAT-EQ", "label": "DALBHARAT", "base": 1845.0, "init_pct": 0.55},
        {"symbol": "NSE:JKCEMENT-EQ", "label": "JKCEMENT", "base": 4420.0, "init_pct": 0.20},
        {"symbol": "NSE:GRASIM-EQ", "label": "GRASIM", "base": 2610.0, "init_pct": -0.35},
        {"symbol": "NSE:SHREECEM-EQ", "label": "SHREECEM", "base": 26850.0, "init_pct": -0.60},
        {"symbol": "NSE:ULTRACEMCO-EQ", "label": "ULTRACEMCO", "base": 11680.0, "init_pct": -0.75},
        {"symbol": "NSE:AMBUJACEM-EQ", "label": "AMBUJACEM", "base": 542.0, "init_pct": -1.15},
    ],
    "REALTY": [
        {"symbol": "NSE:DLF-EQ", "label": "DLF", "base": 858.0, "init_pct": 1.15},
        {"symbol": "NSE:LODHA-EQ", "label": "LODHA", "base": 1345.0, "init_pct": 0.40},
        {"symbol": "NSE:OBEROIRLTY-EQ", "label": "OBEROIRLTY", "base": 2110.0, "init_pct": -0.75},
        {"symbol": "NSE:GODREJPROP-EQ", "label": "GODREJPROP", "base": 2840.0, "init_pct": -0.95},
        {"symbol": "NSE:PHOENIXLTD-EQ", "label": "PHOENIXLTD", "base": 1685.0, "init_pct": -0.60},
        {"symbol": "NSE:PRESTIGE-EQ", "label": "PRESTIGE", "base": 1720.0, "init_pct": -1.45},
    ],
    "PVT BANK": [
        {"symbol": "NSE:AXISBANK-EQ", "label": "AXISBANK", "base": 1176.5, "init_pct": 1.10},
        {"symbol": "NSE:FEDERALBNK-EQ", "label": "FEDERALBNK", "base": 204.0, "init_pct": 0.85},
        {"symbol": "NSE:HDFCBANK-EQ", "label": "HDFCBANK", "base": 1785.2, "init_pct": 0.25},
        {"symbol": "NSE:ICICIBANK-EQ", "label": "ICICIBANK", "base": 1312.6, "init_pct": -0.55},
        {"symbol": "NSE:KOTAKBANK-EQ", "label": "KOTAKBANK", "base": 1798.4, "init_pct": -1.65},
        {"symbol": "NSE:IDFCFIRSTB-EQ", "label": "IDFCFIRSTB", "base": 64.5, "init_pct": -1.45},
        {"symbol": "NSE:INDUSINDBK-EQ", "label": "INDUSINDBK", "base": 992.0, "init_pct": -2.30},
        {"symbol": "NSE:BANDHANBNK-EQ", "label": "BANDHANBNK", "base": 168.0, "init_pct": -2.10},
    ],
    "ENERGY": [
        {"symbol": "NSE:INOXWIND-EQ", "label": "INOXWIND", "base": 196.0, "init_pct": 1.35},
        {"symbol": "NSE:HINDPETRO-EQ", "label": "HINDPETRO", "base": 405.0, "init_pct": 0.90},
        {"symbol": "NSE:SUZLON-EQ", "label": "SUZLON", "base": 64.2, "init_pct": 0.70},
        {"symbol": "NSE:RELIANCE-EQ", "label": "RELIANCE", "base": 1295.4, "init_pct": 0.35},
        {"symbol": "NSE:GAIL-EQ", "label": "GAIL", "base": 202.0, "init_pct": -2.45},
        {"symbol": "NSE:PETRONET-EQ", "label": "PETRONET", "base": 334.0, "init_pct": -2.10},
        {"symbol": "NSE:POWERGRID-EQ", "label": "POWERGRID", "base": 324.0, "init_pct": -1.45},
        {"symbol": "NSE:IREDA-EQ", "label": "IREDA", "base": 218.0, "init_pct": -1.30},
        {"symbol": "NSE:OIL-EQ", "label": "OIL", "base": 472.0, "init_pct": -1.15},
        {"symbol": "NSE:ONGC-EQ", "label": "ONGC", "base": 256.0, "init_pct": -1.05},
    ],
    "FMCG": [
        {"symbol": "NSE:SWIGGY-EQ", "label": "SWIGGY", "base": 542.0, "init_pct": 1.65},
        {"symbol": "NSE:KALYANKJIL-EQ", "label": "KALYANKJIL", "base": 725.0, "init_pct": 1.35},
        {"symbol": "NSE:MARICO-EQ", "label": "MARICO", "base": 642.0, "init_pct": 0.95},
        {"symbol": "NSE:COLPAL-EQ", "label": "COLPAL", "base": 2840.0, "init_pct": 0.75},
        {"symbol": "NSE:GODREJCP-EQ", "label": "GODREJCP", "base": 1145.0, "init_pct": 0.55},
        {"symbol": "NSE:PATANJALI-EQ", "label": "PATANJALI", "base": 1765.0, "init_pct": -4.60},
        {"symbol": "NSE:VMM-EQ", "label": "VMM", "base": 108.0, "init_pct": -3.85},
        {"symbol": "NSE:RADICO-EQ", "label": "RADICO", "base": 2410.0, "init_pct": -3.10},
        {"symbol": "NSE:VBL-EQ", "label": "VBL", "base": 625.0, "init_pct": -2.25},
        {"symbol": "NSE:ITC-EQ", "label": "ITC", "base": 472.6, "init_pct": -1.85},
        {"symbol": "NSE:SUPREMEIND-EQ", "label": "SUPREMEIND", "base": 4820.0, "init_pct": -2.10},
        {"symbol": "NSE:NESTLEIND-EQ", "label": "NESTLEIND", "base": 2255.0, "init_pct": -0.95},
    ],
}


def all_sector_symbols() -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for stocks in SECTORS_CATALOG.values():
        for st in stocks:
            if st["symbol"] not in seen:
                seen.add(st["symbol"])
                out.append(st["symbol"])
    return out


def seed_sector_sim_prices() -> tuple[dict[str, float], dict[str, float]]:
    prices: dict[str, float] = {}
    opens: dict[str, float] = {}
    for stocks in SECTORS_CATALOG.values():
        for st in stocks:
            sym = st["symbol"]
            base = float(st["base"])
            pct = float(st["init_pct"])
            opens[sym] = base
            prices[sym] = round(base * (1.0 + pct / 100.0) + random.uniform(-0.1, 0.1), 2)
    return prices, opens


def build_sectors_payload(quotes: dict[str, dict[str, float]]) -> dict[str, Any]:
    sectors_list: list[dict[str, Any]] = []
    total_up = 0
    total_down = 0
    total_flat = 0

    for sector_name, stocks_meta in SECTORS_CATALOG.items():
        stocks_out: list[dict[str, Any]] = []
        up_cnt = 0
        down_cnt = 0
        flat_cnt = 0

        for meta in stocks_meta:
            sym = meta["symbol"]
            q = quotes.get(sym, {"ltp": meta["base"], "change": 0.0, "change_pct": 0.0})
            pct = round(float(q.get("change_pct") or 0.0), 2)
            chg = round(float(q.get("change") or 0.0), 2)
            ltp = round(float(q.get("ltp") or meta["base"]), 2)
            if pct > 0.01:
                up_cnt += 1
            elif pct < -0.01:
                down_cnt += 1
            else:
                flat_cnt += 1

            stocks_out.append(
                {
                    "symbol": sym,
                    "label": meta["label"],
                    "ltp": ltp,
                    "change": chg,
                    "change_pct": pct,
                    "weight": round(max(0.6, abs(pct) + 0.8), 2),
                }
            )

        stocks_out.sort(key=lambda s: abs(s["change_pct"]), reverse=True)
        total_up += up_cnt
        total_down += down_cnt
        total_flat += flat_cnt

        avg_pct = round(
            sum(s["change_pct"] for s in stocks_out) / max(1, len(stocks_out)), 2
        )
        # Sector score amplifies breadth * average % change like institutional Sector Scope
        breadth_ratio = (up_cnt - down_cnt) / max(1, len(stocks_out))
        sector_score = round(avg_pct * (1.0 + abs(breadth_ratio) * 0.6), 2)

        top_gainer = max(stocks_out, key=lambda s: s["change_pct"])
        top_loser = min(stocks_out, key=lambda s: s["change_pct"])

        sectors_list.append(
            {
                "sector": sector_name,
                "total": len(stocks_out),
                "up": up_cnt,
                "down": down_cnt,
                "flat": flat_cnt,
                "avg_chg_pct": avg_pct,
                "score": sector_score,
                "top_gainer": {
                    "label": top_gainer["label"],
                    "change_pct": top_gainer["change_pct"],
                },
                "top_loser": {
                    "label": top_loser["label"],
                    "change_pct": top_loser["change_pct"],
                },
                "stocks": stocks_out,
            }
        )

    sectors_list.sort(key=lambda x: x["score"], reverse=True)
    return {
        "total_sectors": len(sectors_list),
        "total_up": total_up,
        "total_down": total_down,
        "total_flat": total_flat,
        "top_sector": {
            "sector": sectors_list[0]["sector"],
            "score": sectors_list[0]["score"],
            "up": sectors_list[0]["up"],
            "down": sectors_list[0]["down"],
        }
        if sectors_list
        else {},
        "weakest_sector": {
            "sector": sectors_list[-1]["sector"],
            "score": sectors_list[-1]["score"],
            "up": sectors_list[-1]["up"],
            "down": sectors_list[-1]["down"],
        }
        if sectors_list
        else {},
        "sectors": sectors_list,
    }
