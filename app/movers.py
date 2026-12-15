"""Index Movers: point contribution attribution, Gainers/Losers breadth, Donut & Drivers ranking."""

from __future__ import annotations

from typing import Any

INDEX_MOVERS_META: dict[str, dict[str, Any]] = {
    "NIFTY50": {
        "title": "NIFTY 50",
        "tab_label": "NIFTY50",
        "snapshot_key": "NIFTY",
        "fyers_symbol": "NSE:NIFTY50-INDEX",
        "default_spot": 25900.0,
        "constituents": [
            ("HDFCBANK", 11.4), ("ICICIBANK", 8.3), ("RELIANCE", 8.1), ("INFY", 5.8),
            ("BHARTIARTL", 4.2), ("LT", 4.1), ("ITC", 4.0), ("TCS", 3.9),
            ("SBIN", 3.1), ("AXISBANK", 3.0), ("KOTAKBANK", 2.6), ("M&M", 2.4),
            ("BAJFINANCE", 2.2), ("HINDUNILVR", 2.1), ("SUNPHARMA", 1.9), ("MARUTI", 1.6),
            ("HCLTECH", 1.6), ("NTPC", 1.5), ("TATAMOTORS", 1.5), ("POWERGRID", 1.3),
            ("TITAN", 1.3), ("ULTRACEMCO", 1.2), ("TRENT", 1.2), ("ASIANPAINT", 1.1),
            ("TATASTEEL", 1.1), ("COALINDIA", 1.0), ("ONGC", 1.0), ("ADANIENT", 0.9),
            ("BAJAJFINSV", 0.9), ("JSWSTEEL", 0.9), ("GRASIM", 0.9), ("BEL", 0.9),
            ("TECHM", 0.9), ("BAJAJ-AUTO", 0.9), ("CIPLA", 0.8), ("DRREDDY", 0.8),
            ("WIPRO", 0.8), ("HINDALCO", 0.8), ("ADANIPORTS", 0.8), ("NESTLEIND", 0.8),
            ("EICHERMOT", 0.7), ("SBILIFE", 0.7), ("HDFCLIFE", 0.7), ("INDUSINDBK", 0.6),
            ("APOLLOHOSP", 0.6), ("DIVISLAB", 0.6), ("BRITANNIA", 0.6), ("TATACONSUM", 0.6),
            ("HEROMOTOCO", 0.5), ("BPCL", 0.5),
        ],
    },
    "BANKNIFTY": {
        "title": "BANK NIFTY",
        "tab_label": "BANKNIFTY",
        "snapshot_key": "BANKNIFTY",
        "fyers_symbol": "NSE:NIFTYBANK-INDEX",
        "default_spot": 54200.0,
        "constituents": [
            ("HDFCBANK", 28.5), ("ICICIBANK", 24.5), ("SBIN", 10.6), ("AXISBANK", 9.4),
            ("KOTAKBANK", 9.2), ("INDUSINDBK", 4.5), ("FEDERALBNK", 3.2), ("BANKBARODA", 2.8),
            ("IDFCFIRSTB", 2.5), ("PNB", 2.0), ("AUBANK", 1.6), ("CANBK", 1.2),
        ],
    },
    "FINNIFTY": {
        "title": "FIN NIFTY",
        "tab_label": "FINNIFTY",
        "snapshot_key": "FINNIFTY",
        "fyers_symbol": "NSE:FINNIFTY-INDEX",
        "default_spot": 26100.0,
        "constituents": [
            ("HDFCBANK", 30.8), ("ICICIBANK", 22.1), ("BAJFINANCE", 8.4), ("SBIN", 6.8),
            ("AXISBANK", 6.5), ("KOTAKBANK", 6.2), ("BAJAJFINSV", 3.4), ("SBILIFE", 2.9),
            ("HDFCLIFE", 2.6), ("CHOLAFIN", 2.4), ("SHRIRAMFIN", 2.1), ("JIOFIN", 1.8),
            ("PFC", 1.6), ("RECLTD", 1.4), ("ICICIPRULI", 1.0),
        ],
    },
    "MIDCPNIFTY": {
        "title": "MIDCAP NIFTY",
        "tab_label": "MIDCPNIFTY",
        "snapshot_key": "MIDCPNIFTY",
        "fyers_symbol": "NSE:MIDCPNIFTY-INDEX",
        "default_spot": 13450.0,
        "constituents": [
            ("MAXHEALTH", 5.8), ("PERSISTENT", 5.4), ("COFORGE", 4.8), ("PBFINTECH", 4.6),
            ("DIXON", 4.5), ("BSE", 4.4), ("INDHOTEL", 4.3), ("LUPIN", 3.9),
            ("AUROPHARMA", 3.8), ("FEDERALBNK", 3.8), ("HDFCAMC", 3.7), ("CUMMINSIND", 3.6),
            ("VOLTAS", 3.5), ("POLYCAB", 3.4), ("YESBANK", 3.2), ("IDFCFIRSTB", 3.2),
            ("ASHOKLEY", 3.1), ("PETRONET", 3.0), ("MPHASIS", 3.0), ("GMRAIRPORT", 2.8),
            ("UPL", 2.7), ("FORTIS", 2.7), ("MFSL", 2.6), ("NMDC", 2.6), ("GODREJPROP", 2.6),
        ],
    },
    "SENSEX": {
        "title": "BSE SENSEX",
        "tab_label": "SENSEX",
        "snapshot_key": "SENSEX",
        "fyers_symbol": "BSE:SENSEX-INDEX",
        "default_spot": 84850.0,
        "constituents": [
            ("HDFCBANK", 13.4), ("ICICIBANK", 9.8), ("RELIANCE", 9.6), ("INFY", 6.9),
            ("BHARTIARTL", 4.9), ("LT", 4.8), ("ITC", 4.7), ("TCS", 4.6),
            ("SBIN", 3.7), ("AXISBANK", 3.6), ("KOTAKBANK", 3.0), ("M&M", 2.8),
            ("BAJFINANCE", 2.6), ("HINDUNILVR", 2.5), ("SUNPHARMA", 2.3), ("MARUTI", 1.9),
            ("HCLTECH", 1.9), ("NTPC", 1.8), ("TATAMOTORS", 1.8), ("POWERGRID", 1.5),
            ("TITAN", 1.5), ("ULTRACEMCO", 1.4), ("ASIANPAINT", 1.3), ("TATASTEEL", 1.3),
            ("TECHM", 1.1), ("BAJAJFINSV", 1.1), ("JSWSTEEL", 1.0), ("ADANIPORTS", 0.9),
            ("NESTLEIND", 0.9), ("INDUSINDBK", 0.7),
        ],
    },
    "NIFTYIT": {
        "title": "NIFTY IT",
        "tab_label": "NIFTY IT",
        "snapshot_key": None,
        "fyers_symbol": "NSE:NIFTYIT-INDEX",
        "default_spot": 43800.0,
        "constituents": [
            ("INFY", 27.5), ("TCS", 24.0), ("HCLTECH", 11.2), ("TECHM", 9.8),
            ("WIPRO", 9.2), ("LTIM", 6.4), ("PERSISTENT", 5.8), ("COFORGE", 3.2),
            ("MPHASIS", 1.8), ("LTTS", 1.1),
        ],
    },
}

MOVER_INDEX_ORDER = ["NIFTY50", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "SENSEX", "NIFTYIT"]


def get_mover_symbols(index_key: str) -> list[str]:
    meta = INDEX_MOVERS_META.get(index_key.upper(), INDEX_MOVERS_META["NIFTY50"])
    syms = [f"NSE:{lbl}-EQ" for lbl, _ in meta["constituents"]]
    if meta["fyers_symbol"] not in syms:
        syms.append(meta["fyers_symbol"])
    return syms


def build_index_movers_payload(
    index_key: str,
    quotes: dict[str, dict[str, float]],
    spot_override: float | None = None,
    change_override: float | None = None,
    change_pct_override: float | None = None,
) -> dict[str, Any]:
    key_u = index_key.upper()
    if key_u == "NIFTY":
        key_u = "NIFTY50"
    elif key_u == "MIDCAP":
        key_u = "MIDCPNIFTY"
    meta = INDEX_MOVERS_META.get(key_u, INDEX_MOVERS_META["NIFTY50"])

    idx_q = quotes.get(meta["fyers_symbol"], {})
    spot = float(spot_override if spot_override is not None and spot_override > 0 else (idx_q.get("ltp") or meta["default_spot"]))
    total_w = sum(w for _, w in meta["constituents"]) or 100.0

    drivers: list[dict[str, Any]] = []
    gainers = 0
    losers = 0
    flat = 0
    sum_pts = 0.0

    for lbl, raw_w in meta["constituents"]:
        sym = f"NSE:{lbl}-EQ"
        w_norm = (raw_w / total_w) * 100.0
        q = quotes.get(sym, {})
        ltp = float(q.get("ltp") or 0.0)
        chg = float(q.get("change") or 0.0)
        chg_pct = float(q.get("change_pct") or 0.0)

        if chg_pct > 0.005:
            gainers += 1
        elif chg_pct < -0.005:
            losers += 1
        else:
            flat += 1

        pts = spot * (w_norm / 100.0) * (chg_pct / 100.0)
        sum_pts += pts
        drivers.append(
            {
                "symbol": sym,
                "label": lbl,
                "ltp": round(ltp, 2),
                "change": round(chg, 2),
                "change_pct": round(chg_pct, 2),
                "weight": round(w_norm, 1),
                "pts": round(pts, 2),
                "abs_pts": round(abs(pts), 4),
            }
        )

    drivers.sort(key=lambda d: d["abs_pts"], reverse=True)
    max_abs = max([d["abs_pts"] for d in drivers] or [1.0]) or 1.0
    for rank, d in enumerate(drivers, start=1):
        d["rank"] = rank
        d["bar_pct"] = round((d["abs_pts"] / max_abs) * 100.0, 1)

    # Top 9 contributors + OTHERS for clean donut chart
    top_n = 9
    donut_slices: list[dict[str, Any]] = []
    for d in drivers[:top_n]:
        if d["abs_pts"] > 0 or len(donut_slices) < top_n:
            donut_slices.append(
                {
                    "label": d["label"],
                    "symbol": d["symbol"],
                    "pts": d["pts"],
                    "abs_pts": round(d["abs_pts"], 2),
                    "weight": d["weight"],
                }
            )
    if len(drivers) > top_n:
        others_pts = round(sum(d["pts"] for d in drivers[top_n:]), 2)
        if abs(others_pts) >= 0.01 or len(donut_slices) > 0:
            donut_slices.append(
                {
                    "label": "OTHERS",
                    "symbol": "",
                    "pts": others_pts,
                    "abs_pts": round(abs(others_pts), 2),
                    "weight": round(sum(d["weight"] for d in drivers[top_n:]), 1),
                }
            )

    net_pts = round(change_override if (change_override is not None and spot_override and spot_override > 0) else (idx_q.get("change") if idx_q.get("ltp") else sum_pts), 2)
    net_pct = round(
        change_pct_override
        if (change_pct_override is not None and spot_override and spot_override > 0)
        else (idx_q.get("change_pct") if idx_q.get("ltp") else ((sum_pts / spot) * 100.0 if spot > 0 else 0.0)),
        2,
    )
    # Keep header pts consistent with Drivers sum when live spot diff isn't populated
    drivers_pts_sum = round(sum_pts, 2)

    return {
        "index_key": key_u,
        "title": meta["title"],
        "tab_label": meta["tab_label"],
        "spot": round(spot_override if spot_override and spot_override > 0 else (idx_q.get("ltp") or 0.0), 2),
        "net_pts": net_pts if spot_override and spot_override > 0 else drivers_pts_sum,
        "net_pct": net_pct,
        "drivers_pts_sum": drivers_pts_sum,
        "gainers": gainers,
        "losers": losers,
        "flat": flat,
        "total": len(drivers),
        "donut": donut_slices,
        "drivers": drivers,
        "indices": [
            {"key": k, "label": INDEX_MOVERS_META[k]["tab_label"], "title": INDEX_MOVERS_META[k]["title"]}
            for k in MOVER_INDEX_ORDER
        ],
    }
