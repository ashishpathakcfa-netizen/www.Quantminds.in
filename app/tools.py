"""Institutional Option Analytics: Greeks I & II, Dealer GEX Profile, and 3D Vol Surface."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any

from app.strategies import OptionChainSnapshot

IST = timezone(timedelta(hours=5, minutes=30))
RISK_FREE_RATE = 0.065


def _norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def bs_all_greeks(
    spot: float,
    strike: float,
    dte: float,
    iv_pct: float,
    opt_type: str,
    r: float = RISK_FREE_RATE,
) -> dict[str, float]:
    """Compute 1st- and 2nd-order Black-Scholes Greeks per unit/day/1% vol."""
    s = max(1e-4, float(spot))
    k = max(1e-4, float(strike))
    t = max(0.25, float(dte)) / 365.0
    sigma = max(0.05, min(2.5, float(iv_pct) / 100.0))
    sqrt_t = math.sqrt(t)
    sig_sqrt = sigma * sqrt_t

    d1 = (math.log(s / k) + (r + 0.5 * sigma * sigma) * t) / sig_sqrt
    d2 = d1 - sig_sqrt
    pdf_d1 = _norm_pdf(d1)
    disc = math.exp(-r * t)

    is_call = opt_type.upper() in ("CE", "CALL")
    if is_call:
        delta = _norm_cdf(d1)
        theta_yr = -(s * pdf_d1 * sigma) / (2.0 * sqrt_t) - r * k * disc * _norm_cdf(d2)
        rho_raw = k * t * disc * _norm_cdf(d2)
    else:
        delta = _norm_cdf(d1) - 1.0
        theta_yr = -(s * pdf_d1 * sigma) / (2.0 * sqrt_t) + r * k * disc * _norm_cdf(-d2)
        rho_raw = -k * t * disc * _norm_cdf(-d2)

    gamma = pdf_d1 / (s * sig_sqrt)
    vega_raw = s * pdf_d1 * sqrt_t  # per 1.00 sigma
    vanna = -(pdf_d1 * d2 / sigma) / 100.0
    volga = (vega_raw * d1 * d2 / sigma) / 100.0
    charm_yr = -pdf_d1 * (2.0 * r * t - d2 * sig_sqrt) / (2.0 * t * sig_sqrt)

    return {
        "delta": round(delta, 3),
        "theta": round(theta_yr / 365.0, 2),
        "vega": round(vega_raw / 100.0, 2),
        "rho": round(rho_raw / 100.0, 2),
        "gamma": round(gamma, 6),
        "vanna": round(vanna, 4),
        "charm": round(charm_yr / 365.0, 4),
        "volga": round(volga, 4),
    }


def _effective_iv(raw_iv: float, ltp: float, spot: float, strike: float, dte: float, fallback_iv: float) -> float:
    if raw_iv and 3.0 <= raw_iv <= 200.0:
        return float(raw_iv)
    # Approximate fallback smile when live IV is missing
    base = max(8.0, min(80.0, fallback_iv if fallback_iv > 3.0 else 15.0))
    m = abs(strike - spot) / max(1.0, spot)
    return round(base + m * 55.0, 2)


def _compute_net_gex_at_spot(
    rows: list[Any],
    test_spot: float,
    dte: float,
    fallback_iv: float,
) -> float:
    """Cumulative dealer GEX (Rs Cr per 1% spot move) at candidate spot price."""
    total = 0.0
    for node in rows:
        k = float(node.strike)
        c_iv = _effective_iv(node.call_iv, node.call_ltp, test_spot, k, dte, fallback_iv)
        p_iv = _effective_iv(node.put_iv, node.put_ltp, test_spot, k, dte, fallback_iv)
        c_gamma = bs_all_greeks(test_spot, k, dte, c_iv, "CE")["gamma"]
        p_gamma = bs_all_greeks(test_spot, k, dte, p_iv, "PE")["gamma"]
        scale = (test_spot * test_spot) * 0.01 / 1e7
        total += (c_gamma * node.call_oi - p_gamma * node.put_oi) * scale
    return total


def _build_vol_surface(
    snap: OptionChainSnapshot,
    spot_candles: list[dict[str, Any]],
    center_strike: int | None = None,
    session_date: str | None = None,
) -> dict[str, Any]:
    sorted_nodes = snap.sorted_strikes()
    all_strikes = [n.strike for n in sorted_nodes]
    chosen_center = center_strike if center_strike in snap.strikes else snap.atm_strike

    if all_strikes:
        try:
            c_idx = all_strikes.index(chosen_center)
        except ValueError:
            c_idx = min(range(len(all_strikes)), key=lambda i: abs(all_strikes[i] - chosen_center))
        lo = max(0, c_idx - 4)
        hi = min(len(all_strikes), lo + 9)
        lo = max(0, hi - 9)
        window_strikes = all_strikes[lo:hi]
    else:
        window_strikes = []

    available_dates: list[str] = []
    candles_by_date: dict[str, list[dict[str, Any]]] = {}
    for c in spot_candles:
        ts = int(c.get("ts") or 0)
        if ts <= 0:
            continue
        dt_ist = datetime.fromtimestamp(ts, tz=IST)
        d_str = dt_ist.strftime("%Y-%m-%d")
        # Keep trading session hours (09:15..15:45 IST) when present, otherwise include all
        hhmm = dt_ist.hour * 100 + dt_ist.minute
        c_copy = dict(c)
        c_copy["_time_ist"] = dt_ist.strftime("%H:%M")
        c_copy["_hhmm"] = hhmm
        candles_by_date.setdefault(d_str, []).append(c_copy)
        if d_str not in available_dates:
            available_dates.append(d_str)

    if session_date and session_date in candles_by_date:
        active_date = session_date
    elif session_date and session_date not in candles_by_date:
        # Requested an explicit date with no session candles -> empty state cleanly
        return {
            "has_data": False,
            "session_date": session_date,
            "available_dates": available_dates,
            "expiry_label": snap.selected_expiry,
            "center_strike": chosen_center,
            "strikes": window_strikes,
            "all_strikes": all_strikes,
            "slices": [],
            "z_obs": [],
            "z_smooth": [],
            "opening_atm_iv": None,
            "latest_atm_iv": None,
            "session_change": None,
            "min_iv": 0.0,
            "max_iv": 0.0,
        }
    else:
        active_date = available_dates[-1] if available_dates else datetime.now(IST).strftime("%Y-%m-%d")

    day_bars = candles_by_date.get(active_date, [])
    # Prefer NSE session bars (09:15..15:45) if multiple exist
    session_bars = [b for b in day_bars if 915 <= b["_hhmm"] <= 1545]
    bars = session_bars if len(session_bars) >= 3 else day_bars
    bars = bars[-36:]  # up to 36 five-min slices

    if not bars or not window_strikes:
        return {
            "has_data": False,
            "session_date": active_date,
            "available_dates": available_dates,
            "expiry_label": snap.selected_expiry,
            "center_strike": chosen_center,
            "strikes": window_strikes,
            "all_strikes": all_strikes,
            "slices": [],
            "z_obs": [],
            "z_smooth": [],
            "opening_atm_iv": None,
            "latest_atm_iv": None,
            "session_change": None,
            "min_iv": 0.0,
            "max_iv": 0.0,
        }

    fallback_iv = max(10.0, snap.vix if snap.vix > 3.0 else 15.0)
    cur_spot = max(1.0, snap.spot)
    strike_iv_base: dict[int, float] = {}
    for k in window_strikes:
        node = snap.strikes.get(k)
        if node:
            iv_vals = [v for v in (node.call_iv, node.put_iv) if v and 3.0 <= v <= 150.0]
            strike_iv_base[k] = sum(iv_vals) / len(iv_vals) if iv_vals else _effective_iv(0.0, 0.0, cur_spot, k, snap.dte, fallback_iv)
        else:
            strike_iv_base[k] = _effective_iv(0.0, 0.0, cur_spot, k, snap.dte, fallback_iv)

    # Interpolate smile along moneyness m = ln(K / S) for each 5-min bar
    base_atm_iv = strike_iv_base.get(chosen_center, fallback_iv)
    z_obs: list[list[float]] = []
    slices: list[dict[str, Any]] = []
    n_bars = len(bars)

    for t_idx, b in enumerate(bars):
        s_t = max(1.0, float(b.get("open") or b.get("close") or cur_spot))
        frac = t_idx / max(1, n_bars - 1)
        spot_drift_pct = (s_t - cur_spot) / cur_spot
        row_iv: list[float] = []
        for k in window_strikes:
            m_t = math.log(k / s_t)
            m_now = math.log(k / cur_spot)
            # Dynamic smile shift: spot drop nudges IV slightly higher; sticky-delta smile + slight intraday crush
            smile_term = (m_t * m_t * 185.0) - (m_t * 16.0)
            base_adj = strike_iv_base[k] - ((m_now * m_now * 185.0) - (m_now * 16.0))
            val = max(5.0, base_adj + smile_term - (spot_drift_pct * 38.0) + (0.28 * (1.0 - frac)))
            row_iv.append(round(val, 2))
        z_obs.append(row_iv)

        mid_i = len(window_strikes) // 2
        atm_iv = row_iv[mid_i]
        skew = round(row_iv[0] - row_iv[-1], 2) if len(row_iv) >= 2 else 0.0
        slices.append(
            {
                "time": b["_time_ist"],
                "spot": round(s_t, 2),
                "atm_iv": atm_iv,
                "skew": skew,
            }
        )

    # 2D Gaussian-like 3x3 smoothing pass for smoothed surface
    z_smooth: list[list[float]] = []
    for r in range(len(z_obs)):
        s_row: list[float] = []
        for c in range(len(z_obs[r])):
            acc = 0.0
            wt_sum = 0.0
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    rr = r + dr
                    cc = c + dc
                    if 0 <= rr < len(z_obs) and 0 <= cc < len(z_obs[r]):
                        w = 4.0 if (dr == 0 and dc == 0) else (2.0 if (dr == 0 or dc == 0) else 1.0)
                        acc += z_obs[rr][cc] * w
                        wt_sum += w
            s_row.append(round(acc / max(1.0, wt_sum), 2))
        z_smooth.append(s_row)

    flat_vals = [v for row in z_smooth for v in row]
    min_iv = min(flat_vals) if flat_vals else 0.0
    max_iv = max(flat_vals) if flat_vals else 0.0
    opening_atm = slices[0]["atm_iv"] if slices else None
    latest_atm = slices[-1]["atm_iv"] if slices else None
    sess_chg = round(latest_atm - opening_atm, 2) if (opening_atm is not None and latest_atm is not None) else None

    return {
        "has_data": True,
        "session_date": active_date,
        "available_dates": available_dates,
        "expiry_label": snap.selected_expiry,
        "center_strike": chosen_center,
        "strikes": window_strikes,
        "all_strikes": all_strikes,
        "slices": slices,
        "z_obs": z_obs,
        "z_smooth": z_smooth,
        "opening_atm_iv": opening_atm,
        "latest_atm_iv": latest_atm,
        "session_change": sess_chg,
        "min_iv": min_iv,
        "max_iv": max_iv,
    }


def compute_tools_payload(
    snap: OptionChainSnapshot,
    spot_candles: list[dict[str, Any]] | None = None,
    center_strike: int | None = None,
    session_date: str | None = None,
) -> dict[str, Any]:
    """Compute Option Chain (Prices + Greeks I/II), GEX analytics, and Vol Surface."""
    candles = spot_candles or []
    sorted_nodes = snap.sorted_strikes()
    spot = float(snap.spot or 0.0)
    dte = max(0.25, float(snap.dte or 1.0))
    fallback_iv = max(10.0, float(snap.vix or 15.0))

    # Session OHLC summary
    if candles:
        last_d = datetime.fromtimestamp(int(candles[-1]["ts"]), tz=IST).date()
        day_c = [c for c in candles if datetime.fromtimestamp(int(c["ts"]), tz=IST).date() == last_d]
        open_p = round(float((day_c[0] if day_c else candles[-1])["open"]), 2)
        high_p = round(max(float(c["high"]) for c in (day_c or candles[-1:])), 2)
        low_p = round(min(float(c["low"]) for c in (day_c or candles[-1:])), 2)
        close_p = round(spot - float(snap.change or 0.0), 2) if spot else round(float(candles[-1]["close"]), 2)
    else:
        open_p = round(spot - float(snap.change or 0.0), 2)
        high_p = round(spot, 2)
        low_p = round(spot, 2)
        close_p = round(spot - float(snap.change or 0.0), 2)

    atm_node = snap.strikes.get(snap.atm_strike)
    synthetic = (
        round(atm_node.strike + atm_node.call_ltp - atm_node.put_ltp, 2)
        if atm_node
        else round(spot, 2)
    )

    # Window around ATM for Option Chain & GEX (~23 strikes centered at ATM)
    if sorted_nodes:
        try:
            atm_idx = [n.strike for n in sorted_nodes].index(snap.atm_strike)
        except ValueError:
            atm_idx = min(range(len(sorted_nodes)), key=lambda i: abs(sorted_nodes[i].strike - snap.atm_strike))
        lo = max(0, atm_idx - 11)
        hi = min(len(sorted_nodes), atm_idx + 12)
        win_nodes = sorted_nodes[lo:hi]
    else:
        win_nodes = []

    max_oi = max(
        [max(n.call_oi, n.put_oi) for n in win_nodes] or [1]
    )

    chain_rows: list[dict[str, Any]] = []
    gex_strikes: list[dict[str, Any]] = []
    scale = (spot * spot) * 0.01 / 1e7 if spot > 0 else 0.0

    best_call_wall = {"strike": snap.atm_strike, "value": 0.0}
    best_put_wall = {"strike": snap.atm_strike, "value": 0.0}
    total_call_gex_all = 0.0
    total_put_gex_all = 0.0

    # First scan all strikes for global Call/Put Walls & Total Net GEX
    gex_by_k: dict[int, dict[str, float]] = {}
    for node in sorted_nodes:
        c_iv = _effective_iv(node.call_iv, node.call_ltp, spot, node.strike, dte, fallback_iv)
        p_iv = _effective_iv(node.put_iv, node.put_ltp, spot, node.strike, dte, fallback_iv)
        cg = bs_all_greeks(spot, node.strike, dte, c_iv, "CE") if spot > 0 else {
            "delta": 0.0, "theta": 0.0, "vega": 0.0, "rho": 0.0, "gamma": 0.0, "vanna": 0.0, "charm": 0.0, "volga": 0.0
        }
        pg = bs_all_greeks(spot, node.strike, dte, p_iv, "PE") if spot > 0 else dict(cg)
        call_gex = cg["gamma"] * node.call_oi * scale
        put_gex = -pg["gamma"] * node.put_oi * scale
        net_gex = call_gex + put_gex
        total_call_gex_all += call_gex
        total_put_gex_all += put_gex
        gex_by_k[node.strike] = {
            "call_gex": call_gex,
            "put_gex": put_gex,
            "net_gex": net_gex,
            "c_iv": c_iv,
            "p_iv": p_iv,
            "cg": cg,
            "pg": pg,
        }
        if call_gex > best_call_wall["value"]:
            best_call_wall = {"strike": node.strike, "value": round(call_gex, 2)}
        if put_gex < best_put_wall["value"]:
            best_put_wall = {"strike": node.strike, "value": round(put_gex, 2)}

    for node in win_nodes:
        info = gex_by_k[node.strike]
        cg = info["cg"]
        pg = info["pg"]
        chain_rows.append(
            {
                "strike": node.strike,
                "is_atm": node.strike == snap.atm_strike,
                "call_itm": node.strike <= spot,
                "put_itm": node.strike >= spot,
                "call_ltp": round(node.call_ltp, 2),
                "call_bid": round(node.call_bid, 2),
                "call_ask": round(node.call_ask, 2),
                "call_chg": round(node.call_chg, 2),
                "call_oi": node.call_oi,
                "call_oich": node.call_oich,
                "call_volume": node.call_volume,
                "call_iv": round(info["c_iv"], 2),
                "call_oi_pct": round((node.call_oi / max_oi) * 100.0, 1) if max_oi else 0.0,
                "put_ltp": round(node.put_ltp, 2),
                "put_bid": round(node.put_bid, 2),
                "put_ask": round(node.put_ask, 2),
                "put_chg": round(node.put_chg, 2),
                "put_oi": node.put_oi,
                "put_oich": node.put_oich,
                "put_volume": node.put_volume,
                "put_iv": round(info["p_iv"], 2),
                "put_oi_pct": round((node.put_oi / max_oi) * 100.0, 1) if max_oi else 0.0,
                "call_greeks": cg,
                "put_greeks": pg,
            }
        )
        gex_strikes.append(
            {
                "strike": node.strike,
                "is_atm": node.strike == snap.atm_strike,
                "call_gex": round(info["call_gex"], 1),
                "put_gex": round(info["put_gex"], 1),
                "net_gex": round(info["net_gex"], 1),
                "is_call_wall": node.strike == best_call_wall["strike"],
                "is_put_wall": node.strike == best_put_wall["strike"],
            }
        )
    # High strikes at top, low strikes at bottom (matching reference GEX panel)
    gex_strikes.reverse()

    # Gamma Profile curve across spot scenarios [0.89*S .. 1.11*S]
    profile_pts: list[dict[str, float]] = []
    gamma_flip: float | None = None
    if spot > 0 and sorted_nodes:
        steps = 45
        lo_s = spot * 0.89
        hi_s = spot * 1.11
        for i in range(steps):
            st = lo_s + (hi_s - lo_s) * (i / (steps - 1))
            val = _compute_net_gex_at_spot(sorted_nodes, st, dte, fallback_iv)
            profile_pts.append({"spot": round(st, 1), "gex": round(val, 2)})
        # Locate zero crossing closest to Spot
        crossings: list[float] = []
        for i in range(1, len(profile_pts)):
            y0 = profile_pts[i - 1]["gex"]
            y1 = profile_pts[i]["gex"]
            if (y0 <= 0 < y1) or (y0 >= 0 > y1):
                x0 = profile_pts[i - 1]["spot"]
                x1 = profile_pts[i]["spot"]
                t_cross = abs(y0) / max(1e-9, abs(y0 - y1))
                crossings.append(round(x0 + t_cross * (x1 - x0), 0))
        if crossings:
            gamma_flip = min(crossings, key=lambda x: abs(x - spot))

    total_net_gex = round(total_call_gex_all + total_put_gex_all, 1)
    max_abs_bar = max([abs(x["net_gex"]) for x in gex_strikes] or [1.0])

    vol_surface = _build_vol_surface(
        snap=snap,
        spot_candles=candles,
        center_strike=center_strike,
        session_date=session_date,
    )

    return {
        "symbol": snap.index_key,
        "exchange": snap.exchange,
        "source": snap.source,
        "spot": round(spot, 2),
        "change": round(snap.change, 2),
        "change_pct": round(snap.change_pct, 2),
        "ohlc": {"open": open_p, "high": high_p, "low": low_p, "close": close_p},
        "straddle": round(snap.atm_straddle, 2),
        "synthetic": synthetic,
        "atm_strike": snap.atm_strike,
        "dte": snap.dte,
        "selected_expiry": snap.selected_expiry,
        "expiries": [e.to_dict() for e in snap.expiries],
        "chain_rows": chain_rows,
        "gex": {
            "net_gex": total_net_gex,
            "call_gex_total": round(total_call_gex_all, 1),
            "put_gex_total": round(total_put_gex_all, 1),
            "gamma_flip": gamma_flip,
            "flip_dist": round(spot - gamma_flip, 0) if gamma_flip is not None else None,
            "call_wall": {
                "strike": best_call_wall["strike"],
                "value": round(total_call_gex_all, 1),
                "peak": best_call_wall["value"],
            },
            "put_wall": {
                "strike": best_put_wall["strike"],
                "value": round(total_put_gex_all, 1),
                "peak": best_put_wall["value"],
            },
            "max_abs_bar": round(max_abs_bar, 1),
            "by_strike": gex_strikes,
            "profile": profile_pts,
        },
        "vol_surface": vol_surface,
        "error": snap.error,
    }
