"""Option chain models and live strategy matrix calculations."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class StrikeData:
    strike: int
    call_ltp: float = 0.0
    put_ltp: float = 0.0
    call_chg: float = 0.0
    put_chg: float = 0.0
    call_bid: float = 0.0
    call_ask: float = 0.0
    put_bid: float = 0.0
    put_ask: float = 0.0
    call_delta: float = 0.0
    put_delta: float = 0.0
    call_oi: int = 0
    put_oi: int = 0
    call_oich: int = 0
    put_oich: int = 0
    call_iv: float = 0.0
    put_iv: float = 0.0
    call_volume: int = 0
    put_volume: int = 0
    call_symbol: str = ""
    put_symbol: str = ""

    @property
    def straddle(self) -> float:
        return round(self.call_ltp + self.put_ltp, 2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "strike": self.strike,
            "call_ltp": round(self.call_ltp, 2),
            "put_ltp": round(self.put_ltp, 2),
            "call_chg": round(self.call_chg, 2),
            "put_chg": round(self.put_chg, 2),
            "call_bid": round(self.call_bid, 2),
            "call_ask": round(self.call_ask, 2),
            "put_bid": round(self.put_bid, 2),
            "put_ask": round(self.put_ask, 2),
            "call_delta": round(self.call_delta, 2),
            "put_delta": round(self.put_delta, 2),
            "straddle": self.straddle,
            "call_oi": self.call_oi,
            "put_oi": self.put_oi,
            "call_oich": self.call_oich,
            "put_oich": self.put_oich,
            "call_iv": round(self.call_iv, 2),
            "put_iv": round(self.put_iv, 2),
            "call_volume": self.call_volume,
            "put_volume": self.put_volume,
            "call_symbol": self.call_symbol,
            "put_symbol": self.put_symbol,
        }


@dataclass
class ExpiryInfo:
    label: str
    dte: int
    token: str  # epoch timestamp for Fyers or date key for simulator/NSE
    flag: str = "W"

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "dte": self.dte,
            "token": self.token,
            "flag": self.flag,
        }


@dataclass
class OptionChainSnapshot:
    index_key: str
    exchange: str
    spot: float
    change: float
    change_pct: float
    atm_strike: int
    atm_straddle: float
    dte: int
    step: int
    lot_size: int
    vix: float
    pcr: float
    selected_expiry: str
    current_straddle: float = 0.0
    current_straddle_chg: float = 0.0
    current_straddle_chg_pct: float = 0.0
    next_straddle: float = 0.0
    next_straddle_chg: float = 0.0
    next_straddle_chg_pct: float = 0.0
    straddle_diff: float = 0.0
    straddle_diff_chg: float = 0.0
    straddle_diff_chg_pct: float = 0.0
    vix_chg: float = 0.0
    vix_chg_pct: float = 0.0
    pcr_chg: float = 0.0
    expiries: list[ExpiryInfo] = field(default_factory=list)
    strikes: dict[int, StrikeData] = field(default_factory=dict)
    source: str = "simulator"
    timestamp: str = ""
    market_open: bool = False
    error: str | None = None

    def sorted_strikes(self) -> list[StrikeData]:
        return [self.strikes[k] for k in sorted(self.strikes.keys())]

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "index_key": self.index_key,
            "exchange": self.exchange,
            "spot": round(self.spot, 2),
            "change": round(self.change, 2),
            "change_pct": round(self.change_pct, 2),
            "atm_strike": self.atm_strike,
            "straddle": round(self.atm_straddle, 2),
            "dte": self.dte,
            "vix": round(self.vix, 2),
            "pcr": round(self.pcr, 2),
        }


def parse_ratio(ratio_str: str, expected_len: int = 3) -> list[float]:
    parts = [float(p.strip()) for p in ratio_str.split(":") if p.strip()]
    if len(parts) != expected_len or any(p <= 0 for p in parts):
        raise ValueError(f"Invalid ratio '{ratio_str}' for {expected_len} legs")
    return [int(p) if p.is_integer() else p for p in parts]


def build_widths(min_w: int, max_w: int, step: int) -> list[int]:
    min_w = max(step, min_w)
    max_w = max(min_w, max_w)
    widths = list(range(max_w, min_w - 1, -step))
    return widths[-5:]


def _window_strikes(
    chain: OptionChainSnapshot,
    rows_each_side: int = 10,
    strike_offset: int = 0,
) -> list[int]:
    if not chain.strikes:
        return []
    all_k = sorted(chain.strikes.keys())
    try:
        idx = all_k.index(chain.atm_strike)
    except ValueError:
        idx = min(range(len(all_k)), key=lambda i: abs(all_k[i] - chain.atm_strike))
    shifted_idx = max(0, min(len(all_k) - 1, idx + strike_offset))
    lo = max(0, shifted_idx - rows_each_side)
    hi = min(len(all_k), shifted_idx + rows_each_side + 1)
    return all_k[lo:hi]


def _get_ltp(chain: OptionChainSnapshot, strike: int, side: str) -> float | None:
    row = chain.strikes.get(strike)
    if row is None:
        return None
    return row.call_ltp if side == "CE" else row.put_ltp


def _get_bid_ask(chain: OptionChainSnapshot, strike: int, side: str) -> tuple[float, float] | None:
    row = chain.strikes.get(strike)
    if row is None:
        return None
    if side == "CE":
        bid = row.call_bid if row.call_bid > 0 else row.call_ltp
        ask = row.call_ask if row.call_ask > 0 else row.call_ltp
    else:
        bid = row.put_bid if row.put_bid > 0 else row.put_ltp
        ask = row.put_ask if row.put_ask > 0 else row.put_ltp
    return bid, ask


def _get_symbol(chain: OptionChainSnapshot, strike: int, side: str) -> str:
    row = chain.strikes.get(strike)
    if row is None:
        return f"{chain.index_key}_{strike}_{side}"
    sym = row.call_symbol if side == "CE" else row.put_symbol
    return sym or f"{chain.index_key}_{strike}_{side}"


def build_legs(
    strategy: str,
    side: str,
    strike: int,
    width: int,
    ratio_str: str,
    chain: OptionChainSnapshot,
    third_leg_offset: int = 0,
    far_chain: OptionChainSnapshot | None = None,
) -> list[dict[str, Any]] | None:
    """Return leg definitions for a given strategy cell, or None if missing strikes."""
    direction = 1 if side == "CE" else -1
    # (signed_qty, strike, opt_type, source_chain, expiry_tag)
    legs_spec: list[tuple[float, int, str, OptionChainSnapshot, str]] = []

    if strategy == "ratio":
        a, b = parse_ratio(ratio_str or "1:2", 2)
        legs_spec = [
            (a, strike, side, chain, "Near"),
            (-b, strike + direction * width, side, chain, "Near"),
        ]
    elif strategy in ("custom_butterfly", "butterfly"):
        a, b, c = parse_ratio(ratio_str or "1:2:1", 3)
        legs_spec = [
            (a, strike, side, chain, "Near"),
            (-b, strike + direction * width, side, chain, "Near"),
            (c, strike + 2 * direction * width, side, chain, "Near"),
        ]
    elif strategy == "broken_wing_butterfly":
        a, b, c = parse_ratio(ratio_str or "1:2:1", 3)
        k3 = strike + direction * (2 * width + third_leg_offset)
        legs_spec = [
            (a, strike, side, chain, "Near"),
            (-b, strike + direction * width, side, chain, "Near"),
            (c, k3, side, chain, "Near"),
        ]
    elif strategy == "iron_fly":
        # Sell 1 ATM/center CE(K) + PE(K), Buy 1 CE(K+W) + PE(K-W)
        legs_spec = [
            (-1, strike, "CE", chain, "Near"),
            (-1, strike, "PE", chain, "Near"),
            (1, strike + width, "CE", chain, "Near"),
            (1, strike - width, "PE", chain, "Near"),
        ]
    elif strategy == "calendar":
        fc = far_chain or chain
        legs_spec = [
            (-1, strike, side, chain, "Near"),
            (1, strike, side, fc, "Far"),
        ]
    elif strategy == "diagonal":
        fc = far_chain or chain
        legs_spec = [
            (-1, strike, side, chain, "Near"),
            (1, strike + direction * width, side, fc, "Far"),
        ]
    elif strategy == "double_diagonal":
        fc = far_chain or chain
        if side == "CE":
            # Sell Near Straddle at K, Buy Far Strangle at K +/- W
            legs_spec = [
                (-1, strike, "CE", chain, "Near"),
                (-1, strike, "PE", chain, "Near"),
                (1, strike + width, "CE", fc, "Far"),
                (1, strike - width, "PE", fc, "Far"),
            ]
        else:
            # Strangle Diagonal: Sell Near K +/- W, Buy Far K +/- 2W
            legs_spec = [
                (-1, strike + width, "CE", chain, "Near"),
                (-1, strike - width, "PE", chain, "Near"),
                (1, strike + 2 * width, "CE", fc, "Far"),
                (1, strike - 2 * width, "PE", fc, "Far"),
            ]
    elif strategy == "straddle":
        qty = 1 if side == "BUY" else -1
        legs_spec = [
            (qty, strike, "CE", chain, "Near"),
            (qty, strike, "PE", chain, "Near"),
        ]
    elif strategy == "strangle":
        qty = 1 if side == "BUY" else -1
        legs_spec = [
            (qty, strike + width, "CE", chain, "Near"),
            (qty, strike - width, "PE", chain, "Near"),
        ]
    else:
        raise ValueError(f"Unknown strategy: {strategy}")

    legs: list[dict[str, Any]] = []
    for signed_qty, k, opt_type, src_chain, exp_tag in legs_spec:
        if strategy in ("straddle", "strangle"):
            ba = _get_bid_ask(src_chain, k, opt_type)
            if ba is None:
                return None
            ltp = ba[1] if signed_qty > 0 else ba[0]
        else:
            ltp = _get_ltp(src_chain, k, opt_type)
        if ltp is None:
            return None
        legs.append(
            {
                "action": "BUY" if signed_qty > 0 else "SELL",
                "qty": abs(signed_qty),
                "signed_qty": signed_qty,
                "option_type": opt_type,
                "strike": k,
                "ltp": round(ltp, 2),
                "expiry_tag": exp_tag,
                "symbol": _get_symbol(src_chain, k, opt_type),
            }
        )
    return legs


def net_cashflow(legs: list[dict[str, Any]]) -> float:
    """Positive = net credit received, Negative = net debit paid."""
    total = 0.0
    for leg in legs:
        total += (-leg["signed_qty"]) * leg["ltp"]
    return round(total, 2)


def _cell_highlight(strategy: str, net_val: float, legs: list[dict[str, Any]]) -> bool:
    if strategy == "ratio":
        return net_val >= -280 and legs[1]["ltp"] >= 1.2
    if strategy in ("custom_butterfly", "butterfly"):
        return -180 <= net_val <= 180 and any(l["ltp"] >= 0.5 for l in legs)
    if strategy == "broken_wing_butterfly":
        # Highlight net-credit or very low-debit broken wing butterflies
        return net_val <= 0 and any(l["ltp"] >= 0.5 for l in legs)
    if strategy == "iron_fly":
        # In risk mode (net_credit - width), highlight negative/contained risk cells (<= 0)
        return net_val <= 0
    if strategy in ("calendar", "diagonal", "double_diagonal"):
        # Highlight negative debit (= net credit received) or ultra-low debit
        return net_val <= 0
    return False


def compute_matrix(
    chain: OptionChainSnapshot,
    strategy: str,
    side: str,
    min_w: int,
    max_w: int,
    ratio_str: str = "1:2:1",
    min_leg_filter: float = 0.0,
    rows_each_side: int = 10,
    strike_offset: int = 0,
    third_leg_offset: int = 0,
    far_chain: OptionChainSnapshot | None = None,
) -> dict[str, Any]:
    widths = build_widths(min_w, max_w, chain.step)
    strikes = _window_strikes(chain, rows_each_side=rows_each_side, strike_offset=strike_offset)
    center_strike = strikes[len(strikes) // 2] if strikes else chain.atm_strike
    rows: list[dict[str, Any]] = []

    is_time_spread = strategy in ("calendar", "diagonal", "double_diagonal")
    fc = far_chain or chain

    for k in strikes:
        cells: list[dict[str, Any]] = []
        row_node = chain.strikes.get(k)
        if strategy == "iron_fly":
            strike_ltp = round(row_node.call_ltp + row_node.put_ltp, 2) if row_node else None
        else:
            strike_ltp = _get_ltp(chain, k, side)
        far_ltp = _get_ltp(fc, k, side)

        if strategy == "calendar":
            legs = build_legs(strategy, side, k, 0, ratio_str, chain, far_chain=fc)
            if legs is not None:
                # Net Debit = Far - Near (matches Diagonal convention: negative = credit)
                val = round(-net_cashflow(legs), 2)
                rounded = int(round(val))
                display = f"{rounded}"
                cells.append(
                    {
                        "width": 0,
                        "value": val,
                        "display": display,
                        "highlight": _cell_highlight(strategy, val, legs),
                    }
                )
            else:
                cells.append({"width": 0, "value": None, "display": "-", "highlight": False})
        else:
            for w in widths:
                legs = build_legs(
                    strategy,
                    side,
                    k,
                    w,
                    ratio_str,
                    chain,
                    third_leg_offset=third_leg_offset,
                    far_chain=fc,
                )
                if legs is None:
                    cells.append({"width": w, "value": None, "display": "-", "highlight": False})
                    continue

                if strategy == "ratio" and min_leg_filter > 0:
                    short_ltp = legs[1]["ltp"]
                    if short_ltp < min_leg_filter:
                        cells.append({"width": w, "value": None, "display": "-", "highlight": False})
                        continue

                cash = net_cashflow(legs)
                # Diagonal & Double Diagonal display Net Debit (Buy Far - Sell Near),
                # while Broken Wing Butterfly also displays Net Debit (Buy - Sell) so negative = credit
                if is_time_spread or strategy == "broken_wing_butterfly":
                    val = round(-cash, 2)
                elif strategy == "iron_fly":
                    # ratio_str == "credit" -> Net Credit; "risk" -> Net Credit - Width
                    val = round(cash, 2) if ratio_str == "credit" else round(cash - w, 2)
                else:
                    val = cash

                rounded = int(round(val))
                display = f"{rounded}" if rounded != 0 else ("-0" if val < -0.05 else "0")
                highlight = (
                    (val > 0 and cash >= w * 0.35)
                    if (strategy == "iron_fly" and ratio_str == "credit")
                    else _cell_highlight(strategy, val, legs)
                )
                cells.append(
                    {
                        "width": w,
                        "value": round(val, 2),
                        "display": display,
                        "highlight": highlight,
                    }
                )

        rows.append(
            {
                "strike": k,
                "ltp": round(strike_ltp, 2) if strike_ltp is not None else 0.0,
                "call_ltp": round(row_node.call_ltp, 2) if row_node else 0.0,
                "put_ltp": round(row_node.put_ltp, 2) if row_node else 0.0,
                "far_ltp": round(far_ltp, 2) if far_ltp is not None else 0.0,
                "is_atm": k == chain.atm_strike,
                "cells": cells,
            }
        )

    return {
        "strategy": strategy,
        "side": side,
        "ratio": ratio_str,
        "center_strike": center_strike,
        "widths": [0] if strategy == "calendar" else widths,
        "rows": rows,
    }


def compute_straddle_matrix(
    chain: OptionChainSnapshot,
    rows_each_side: int = 10,
    strike_offset: int = 0,
) -> dict[str, Any]:
    strikes = _window_strikes(chain, rows_each_side=rows_each_side, strike_offset=strike_offset)
    center_strike = strikes[len(strikes) // 2] if strikes else chain.atm_strike
    rows: list[dict[str, Any]] = []
    for k in strikes:
        ce_ba = _get_bid_ask(chain, k, "CE") or (0.0, 0.0)
        pe_ba = _get_bid_ask(chain, k, "PE") or (0.0, 0.0)
        cb, ca = ce_ba
        pb, pa = pe_ba
        rows.append(
            {
                "strike": k,
                "is_atm": k == chain.atm_strike,
                "call_bid": int(round(cb)),
                "call_ask": int(round(ca)),
                "put_bid": int(round(pb)),
                "put_ask": int(round(pa)),
                "buy": int(round(ca + pa)),
                "sell": int(round(cb + pb)),
            }
        )
    return {
        "strategy": "straddle",
        "center_strike": center_strike,
        "rows": rows,
    }


def compute_strangle_matrix(
    chain: OptionChainSnapshot,
    min_w: int,
    max_w: int,
    rows_each_side: int = 10,
    strike_offset: int = 0,
) -> dict[str, Any]:
    widths = build_widths(min_w, max_w, chain.step)
    strikes = _window_strikes(chain, rows_each_side=rows_each_side, strike_offset=strike_offset)
    center_strike = strikes[len(strikes) // 2] if strikes else chain.atm_strike
    rows: list[dict[str, Any]] = []
    for k in strikes:
        cells: list[dict[str, Any]] = []
        for w in widths:
            ce_ba = _get_bid_ask(chain, k + w, "CE")
            pe_ba = _get_bid_ask(chain, k - w, "PE")
            if ce_ba is None or pe_ba is None:
                cells.append({"width": w, "buy": None, "sell": None})
            else:
                cells.append(
                    {
                        "width": w,
                        "buy": int(round(ce_ba[1] + pe_ba[1])),
                        "sell": int(round(ce_ba[0] + pe_ba[0])),
                    }
                )
        rows.append(
            {
                "strike": k,
                "is_atm": k == chain.atm_strike,
                "cells": cells,
            }
        )
    return {
        "strategy": "strangle",
        "center_strike": center_strike,
        "widths": widths,
        "rows": rows,
    }


def compute_all_matrices(
    chain: OptionChainSnapshot,
    params: dict[str, Any] | None = None,
    near_chain: OptionChainSnapshot | None = None,
    far_chain: OptionChainSnapshot | None = None,
) -> dict[str, Any]:
    p = params or {}
    step = chain.step

    r_min = int(p.get("ratio_min_w", step))
    r_max = int(p.get("ratio_max_w", step * 5))
    r_ratio = str(p.get("ratio_ratio", "1:4"))
    r_call_off = int(p.get("ratio_call_offset", 0))
    r_put_off = int(p.get("ratio_put_offset", 0))
    ce_min = float(p.get("ce_min", 0.0))
    pe_min = float(p.get("pe_min", 0.0))

    cb_min = int(p.get("c_bfly_min_w", step))
    cb_max = int(p.get("c_bfly_max_w", step * 5))
    cb_ratio = str(p.get("c_bfly_ratio", "1:2:1"))
    cb_call_off = int(p.get("cb_call_offset", 0))
    cb_put_off = int(p.get("cb_put_offset", 0))

    bwb_min = int(p.get("bwb_min_w", step))
    bwb_max = int(p.get("bwb_max_w", step * 5))
    bwb_ratio = str(p.get("bwb_ratio", "1:2:1"))
    bwb_3rd_off = int(p.get("bwb_3rd_offset", 0))
    bwb_call_off = int(p.get("bwb_call_offset", 0))
    bwb_put_off = int(p.get("bwb_put_offset", 0))

    cal_mode = str(p.get("cal_mode", "diagonal"))
    if cal_mode not in ("calendar", "diagonal", "double_diagonal"):
        cal_mode = "diagonal"
    cal_min = int(p.get("cal_min_w", step))
    cal_max = int(p.get("cal_max_w", step * 5))
    cal_call_off = int(p.get("cal_call_offset", 0))
    cal_put_off = int(p.get("cal_put_offset", 0))

    ifly_min = int(p.get("ifly_min_w", step * 4))
    ifly_max = int(p.get("ifly_max_w", step * 8))
    ifly_mode = str(p.get("ifly_mode", "risk"))
    if ifly_mode not in ("risk", "credit"):
        ifly_mode = "risk"
    ifly_off = int(p.get("ifly_offset", 0))

    stg_min = int(p.get("strangle_min_w", step))
    stg_max = int(p.get("strangle_max_w", step * 5))
    straddle_off = int(p.get("straddle_offset", 0))
    strangle_off = int(p.get("strangle_offset", 0))

    nc = near_chain or chain
    fc = far_chain or chain

    # Sample ATM Iron Fly summary (middle wing width)
    sample_w = min(ifly_max, max(ifly_min, ((ifly_min + ifly_max) // 2 // step) * step))
    sample_fly: dict[str, Any] = {}
    sample_legs = build_legs("iron_fly", "CE", nc.atm_strike, sample_w, ifly_mode, nc)
    if sample_legs:
        s_credit = net_cashflow(sample_legs)
        s_loss = round(s_credit - sample_w, 2)
        sample_fly = {
            "strike": nc.atm_strike,
            "width": sample_w,
            "max_profit_pts": round(s_credit, 2),
            "max_profit_lot": round(s_credit * nc.lot_size, 2),
            "max_loss_pts": s_loss,
            "max_loss_lot": round(s_loss * nc.lot_size, 2),
            "bep_low": round(nc.atm_strike - s_credit, 0),
            "bep_high": round(nc.atm_strike + s_credit, 0),
        }

    return {
        "ratio": {
            "title": "RATIO",
            "ratio": r_ratio,
            "ratios": ["1:1.5", "1:2", "1:3", "1:4", "2:3"],
            "min_w": r_min,
            "max_w": r_max,
            "ce_min": ce_min,
            "pe_min": pe_min,
            "call": compute_matrix(
                chain, "ratio", "CE", r_min, r_max, r_ratio, ce_min, strike_offset=r_call_off
            ),
            "put": compute_matrix(
                chain, "ratio", "PE", r_min, r_max, r_ratio, pe_min, strike_offset=r_put_off
            ),
        },
        "custom_butterfly": {
            "title": "CUSTOM BUTTERFLY",
            "ratio": cb_ratio,
            "ratios": ["1:2:1", "1:3:2", "1:4:3", "1:5:4", "2:5:3"],
            "min_w": cb_min,
            "max_w": cb_max,
            "call": compute_matrix(
                chain, "custom_butterfly", "CE", cb_min, cb_max, cb_ratio, strike_offset=cb_call_off
            ),
            "put": compute_matrix(
                chain, "custom_butterfly", "PE", cb_min, cb_max, cb_ratio, strike_offset=cb_put_off
            ),
        },
        "broken_wing_butterfly": {
            "title": "BROKEN WING BUTTERFLY",
            "ratio": bwb_ratio,
            "ratios": ["1:2:1", "1:1:1"],
            "min_w": bwb_min,
            "max_w": bwb_max,
            "third_leg_offset": bwb_3rd_off,
            "call": compute_matrix(
                chain,
                "broken_wing_butterfly",
                "CE",
                bwb_min,
                bwb_max,
                bwb_ratio,
                strike_offset=bwb_call_off,
                third_leg_offset=bwb_3rd_off,
            ),
            "put": compute_matrix(
                chain,
                "broken_wing_butterfly",
                "PE",
                bwb_min,
                bwb_max,
                bwb_ratio,
                strike_offset=bwb_put_off,
                third_leg_offset=bwb_3rd_off,
            ),
        },
        "calendar": {
            "title": "CALENDAR",
            "mode": cal_mode,
            "modes": ["calendar", "diagonal", "double_diagonal"],
            "min_w": cal_min,
            "max_w": cal_max,
            "near_expiry": nc.selected_expiry,
            "far_expiry": fc.selected_expiry,
            "call": compute_matrix(
                nc,
                cal_mode,
                "CE",
                cal_min,
                cal_max,
                "1:1",
                strike_offset=cal_call_off,
                far_chain=fc,
            ),
            "put": compute_matrix(
                nc,
                cal_mode,
                "PE",
                cal_min,
                cal_max,
                "1:1",
                strike_offset=cal_put_off,
                far_chain=fc,
            ),
        },
        "iron_fly": {
            "title": "IRON FLY STRATEGY",
            "mode": ifly_mode,
            "min_w": ifly_min,
            "max_w": ifly_max,
            "sample": sample_fly,
            "week1_label": nc.selected_expiry,
            "week1_dte": nc.dte,
            "week1_straddle": round(nc.atm_straddle, 2),
            "week2_label": fc.selected_expiry,
            "week2_dte": fc.dte,
            "week2_straddle": round(fc.atm_straddle, 2),
            "week1": compute_matrix(
                nc, "iron_fly", "CE", ifly_min, ifly_max, ifly_mode, strike_offset=ifly_off
            ),
            "week2": compute_matrix(
                fc, "iron_fly", "CE", ifly_min, ifly_max, ifly_mode, strike_offset=ifly_off
            ),
        },
        "straddle_strangle": {
            "title": "STRADDLE & STRANGLE",
            "min_w": stg_min,
            "max_w": stg_max,
            "straddle": compute_straddle_matrix(chain, strike_offset=straddle_off),
            "strangle": compute_strangle_matrix(chain, stg_min, stg_max, strike_offset=strangle_off),
        },
    }


def estimate_combination_margin(
    chain: OptionChainSnapshot,
    legs: list[dict[str, Any]],
    max_loss_lot: float | str,
    lots: int = 1,
) -> dict[str, float]:
    """Estimate NSE F&O SPAN + Exposure margin with hedged spread benefit."""
    qty_units = max(1, int(chain.lot_size or 1)) * max(1, int(lots or 1))
    spot = float(chain.spot or 0.0)
    notional_per_lot = spot * max(1, int(chain.lot_size or 1))

    long_prem = 0.0
    short_cred = 0.0
    long_lots = 0
    short_lots = 0
    has_ce_short = False
    has_pe_short = False

    for leg in legs:
        q = int(round(float(leg.get("qty") or 1)))
        ltp = float(leg.get("ltp") or 0.0)
        if leg.get("action") == "BUY":
            long_prem += ltp * q * qty_units
            long_lots += q * lots
        else:
            short_cred += ltp * q * qty_units
            short_lots += q * lots
            if leg.get("option_type") == "CE":
                has_ce_short = True
            else:
                has_pe_short = True

    if short_lots == 0:
        req = round(long_prem, 2)
        return {
            "required_margin": req,
            "unhedged_margin": req,
            "margin_benefit": 0.0,
            "long_premium": round(long_prem, 2),
            "short_credit": 0.0,
        }

    naked_per_lot = max(notional_per_lot * 0.115, 45000.0)
    unhedged_total = short_lots * naked_per_lot + long_prem

    hedged_shorts = min(short_lots, long_lots)
    unhedged_shorts = max(0, short_lots - hedged_shorts)
    # Pairing short CE + PE (straddle/strangle) shares one-sided tail risk
    straddle_discount = 0.84 if (has_ce_short and has_pe_short and unhedged_shorts >= 2) else 1.0

    hedged_floor_per_lot = max(notional_per_lot * 0.016, 22000.0)
    defined_loss = abs(min(0.0, float(max_loss_lot))) if isinstance(max_loss_lot, (int, float)) else 0.0

    hedged_margin = max(defined_loss, hedged_shorts * hedged_floor_per_lot) if hedged_shorts > 0 else 0.0
    naked_margin = unhedged_shorts * naked_per_lot * straddle_discount
    req_margin = max(long_prem, hedged_margin + naked_margin + max(0.0, long_prem - short_cred) * 0.2)

    return {
        "required_margin": round(req_margin, 2),
        "unhedged_margin": round(unhedged_total, 2),
        "margin_benefit": round(max(0.0, unhedged_total - req_margin), 2),
        "long_premium": round(long_prem, 2),
        "short_credit": round(short_cred, 2),
    }


def compute_payoff(
    chain: OptionChainSnapshot,
    strategy: str,
    side: str,
    strike: int,
    width: int,
    ratio_str: str = "1:2:1",
    third_leg_offset: int = 0,
    far_chain: OptionChainSnapshot | None = None,
    lots: int = 1,
) -> dict[str, Any]:
    lots_n = max(1, min(100, int(lots or 1)))
    legs = build_legs(
        strategy,
        side,
        strike,
        width,
        ratio_str,
        chain,
        third_leg_offset=third_leg_offset,
        far_chain=far_chain,
    )
    if legs is None:
        raise ValueError("One or more leg strikes are outside the current option chain")

    net_unit = net_cashflow(legs)
    lot = chain.lot_size
    qty_scale = lot * lots_n
    net_lot = round(net_unit * qty_scale, 2)

    for leg in legs:
        leg["total_qty"] = int(round(float(leg["qty"]) * qty_scale))

    all_leg_strikes = [leg["strike"] for leg in legs]
    lo_s = min(all_leg_strikes) - 4 * chain.step
    hi_s = max(all_leg_strikes) + 4 * chain.step
    points_count = 61
    step_f = (hi_s - lo_s) / (points_count - 1)

    curve: list[dict[str, float]] = []
    for i in range(points_count):
        s_val = round(lo_s + i * step_f, 2)
        intrinsic_pnl = 0.0
        for leg in legs:
            if leg["option_type"] == "CE":
                intrinsic = max(0.0, s_val - leg["strike"])
            else:
                intrinsic = max(0.0, leg["strike"] - s_val)
            intrinsic_pnl += leg["signed_qty"] * intrinsic
        pnl_unit = round(intrinsic_pnl + net_unit, 2)
        curve.append(
            {
                "spot": s_val,
                "pnl_unit": pnl_unit,
                "pnl_lot": round(pnl_unit * qty_scale, 2),
            }
        )

    # Check tail slopes for unlimited profit/loss
    net_delta_qty = sum(leg["signed_qty"] for leg in legs)
    max_pnl_unit = max(pt["pnl_unit"] for pt in curve)
    min_pnl_unit = min(pt["pnl_unit"] for pt in curve)

    # Detect breakevens by sign changes
    breakevens: list[float] = []
    for i in range(len(curve) - 1):
        y1, y2 = curve[i]["pnl_unit"], curve[i + 1]["pnl_unit"]
        x1, x2 = curve[i]["spot"], curve[i + 1]["spot"]
        if y1 == 0:
            breakevens.append(round(x1, 1))
        elif (y1 < 0 < y2) or (y1 > 0 > y2):
            be = x1 + (0 - y1) * (x2 - x1) / (y2 - y1)
            breakevens.append(round(be, 1))

    unlimited_loss = (
        (side == "CE" and net_delta_qty < 0)
        or (side == "PE" and net_delta_qty < 0)
    )
    unlimited_profit = (
        (side == "CE" and net_delta_qty > 0)
        or (side == "PE" and net_delta_qty > 0)
    )

    max_profit_lot: float | str = "Unlimited" if unlimited_profit else round(max_pnl_unit * qty_scale, 2)
    max_loss_lot: float | str = "Unlimited" if unlimited_loss else round(min_pnl_unit * qty_scale, 2)

    if isinstance(max_loss_lot, (int, float)):
        risk_amount: float | str = 0.0 if max_loss_lot >= 0 else round(abs(max_loss_lot), 2)
    else:
        risk_amount = "Unlimited"
    reward_amount: float | str = round(max_profit_lot, 2) if isinstance(max_profit_lot, (int, float)) else "Unlimited"

    rr_ratio: float | None = None
    if isinstance(reward_amount, (int, float)) and isinstance(risk_amount, (int, float)):
        if risk_amount > 0:
            rr_ratio = round(reward_amount / risk_amount, 2)
            rr_text = f"1 : {rr_ratio:.2f}"
        elif reward_amount > 0:
            rr_ratio = 99.0
            rr_text = "Risk-Free Credit"
        else:
            rr_text = "0 : 0"
    elif risk_amount == "Unlimited" and isinstance(reward_amount, (int, float)):
        rr_text = f"Unl Risk : ₹{int(round(reward_amount)):,}"
    elif reward_amount == "Unlimited" and isinstance(risk_amount, (int, float)):
        rr_text = f"₹{int(round(risk_amount)):,} : Unl Reward"
    else:
        rr_text = "Unlimited : Unlimited"

    margin_info = estimate_combination_margin(chain, legs, max_loss_lot, lots=lots_n)

    return {
        "index_key": chain.index_key,
        "spot": round(chain.spot, 2),
        "lot_size": lot,
        "lots": lots_n,
        "strategy": strategy,
        "side": side,
        "strike": strike,
        "width": width,
        "ratio": ratio_str,
        "legs": legs,
        "net_credit_unit": net_unit,
        "net_credit_lot": net_lot,
        "max_profit_unit": "Unlimited" if unlimited_profit else round(max_pnl_unit, 2),
        "max_profit_lot": max_profit_lot,
        "max_loss_unit": "Unlimited" if unlimited_loss else round(min_pnl_unit, 2),
        "max_loss_lot": max_loss_lot,
        "risk_amount": risk_amount,
        "reward_amount": reward_amount,
        "risk_reward_ratio": rr_ratio,
        "risk_reward_text": rr_text,
        "required_margin": margin_info["required_margin"],
        "estimated_margin": margin_info["required_margin"],
        "unhedged_margin": margin_info["unhedged_margin"],
        "margin_benefit": margin_info["margin_benefit"],
        "long_premium": margin_info["long_premium"],
        "short_credit": margin_info["short_credit"],
        "margin_source": "estimated",
        "breakevens": sorted(set(breakevens)),
        "curve": curve,
    }


def scan_opportunities(chains: dict[str, OptionChainSnapshot]) -> list[dict[str, Any]]:
    """Scan all indices for attractive Butterfly, Broken Wing Butterfly, and Ratio setups."""
    opportunities: list[dict[str, Any]] = []
    for idx_key, chain in chains.items():
        step = chain.step
        scan_configs = [
            ("custom_butterfly", "1:2:1", [step * 2, step * 3, step * 4]),
            ("custom_butterfly", "1:4:3", [step, step * 2, step * 3]),
            ("broken_wing_butterfly", "1:2:1", [step * 2, step * 3]),
            ("ratio", "1:2", [step * 4, step * 6]),
        ]
        near_strikes = _window_strikes(chain, rows_each_side=5)
        for strat, ratio_str, widths in scan_configs:
            for side in ("CE", "PE"):
                for k in near_strikes:
                    for w in widths:
                        legs = build_legs(strat, side, k, w, ratio_str, chain)
                        if not legs:
                            continue
                        if sum(l["ltp"] for l in legs) < 2.0:
                            continue
                        payoff = compute_payoff(chain, strat, side, k, w, ratio_str)
                        max_p = payoff["max_profit_unit"]
                        max_l = payoff["max_loss_unit"]
                        net_c = payoff["net_credit_unit"]
                        if isinstance(max_p, (int, float)) and isinstance(max_l, (int, float)):
                            if max_l < 0 and max_p > 0:
                                rr = round(max_p / abs(max_l), 2)
                            elif max_l >= 0 and max_p > 0:
                                rr = 99.0  # Risk-free credit arbitrage!
                            else:
                                continue
                        else:
                            # Ratio spread: favor credit spreads near ATM/OTM
                            if net_c > 1.0:
                                rr = round(net_c / max(1.0, chain.step * 0.1), 2)
                            else:
                                continue
                        if rr >= 1.2 or net_c > 0:
                            opportunities.append(
                                {
                                    "index_key": idx_key,
                                    "spot": round(chain.spot, 2),
                                    "dte": chain.dte,
                                    "strategy": strat,
                                    "side": side,
                                    "ratio": ratio_str,
                                    "strike": k,
                                    "width": w,
                                    "net_credit_unit": net_c,
                                    "net_credit_lot": payoff["net_credit_lot"],
                                    "max_profit_unit": max_p,
                                    "max_loss_unit": max_l,
                                    "rr_ratio": rr,
                                    "breakevens": payoff["breakevens"],
                                }
                            )
    opportunities.sort(key=lambda x: (x["rr_ratio"], x["net_credit_unit"]), reverse=True)
    return opportunities[:40]
