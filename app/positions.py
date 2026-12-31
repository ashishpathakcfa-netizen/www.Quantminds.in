"""Paper trading option-combination positions store with live MTM valuation."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.config import BASE_DIR

IST = timezone(timedelta(hours=5, minutes=30))
PAPER_POSITIONS_PATH = BASE_DIR / "paper_positions.json"
LIVE_COMBOS_PATH = BASE_DIR / "live_combos.json"


def _fmt_ist_ts(iso_str: str) -> str:
    raw = str(iso_str or "").strip()
    if not raw:
        return ""
    try:
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=IST)
        else:
            dt = dt.astimezone(IST)
        return dt.strftime("%d %b %I:%M:%S %p")
    except Exception:
        return raw


def compute_legs_payoff_summary(
    legs: list[dict[str, Any]],
    *,
    current_spot: float | None = None,
) -> dict[str, Any]:
    """Compute expiry payoff curve, breakevens, max risk/reward & R:R from saved legs."""
    norm_legs: list[dict[str, Any]] = []
    for lg in legs or []:
        strike = int(lg.get("strike") or 0)
        tot_q = int(lg.get("total_qty") or 0)
        entry_ltp = float(lg.get("entry_ltp") if lg.get("entry_ltp") is not None else (lg.get("ltp") or 0.0))
        opt = "PE" if str(lg.get("option_type") or "").upper() == "PE" else "CE"
        act = "BUY" if str(lg.get("action") or "").upper() == "BUY" else "SELL"
        if strike > 0 and tot_q > 0:
            norm_legs.append(
                {
                    "strike": strike,
                    "total_qty": tot_q,
                    "entry_ltp": entry_ltp,
                    "option_type": opt,
                    "action": act,
                }
            )
    if not norm_legs:
        return {
            "spot": round(float(current_spot or 0.0), 2),
            "max_profit_lot": 0.0,
            "max_loss_lot": 0.0,
            "risk_amount": 0.0,
            "reward_amount": 0.0,
            "risk_reward_text": "—",
            "breakevens": [],
            "curve": [],
        }

    strikes = sorted({lg["strike"] for lg in norm_legs})
    min_k, max_k = strikes[0], strikes[-1]
    span = max(max_k - min_k, 100)
    pad = max(150, int(round(span * 0.65)))
    lo_s = max(50.0, float(min_k - pad))
    hi_s = float(max_k + pad)
    if current_spot and current_spot > 0:
        lo_s = min(lo_s, max(50.0, float(current_spot) - pad * 0.6))
        hi_s = max(hi_s, float(current_spot) + pad * 0.6)

    entry_net_cash = sum(
        (-1.0 if lg["action"] == "BUY" else 1.0) * lg["total_qty"] * lg["entry_ltp"]
        for lg in norm_legs
    )

    points_count = 49
    step_f = (hi_s - lo_s) / max(1, points_count - 1)
    curve: list[dict[str, float]] = []
    for i in range(points_count):
        s_val = round(lo_s + i * step_f, 2)
        intrinsic_pnl = 0.0
        for lg in norm_legs:
            if lg["option_type"] == "CE":
                intrinsic = max(0.0, s_val - lg["strike"])
            else:
                intrinsic = max(0.0, lg["strike"] - s_val)
            mult = 1.0 if lg["action"] == "BUY" else -1.0
            intrinsic_pnl += mult * lg["total_qty"] * intrinsic
        curve.append({"spot": s_val, "pnl_lot": round(entry_net_cash + intrinsic_pnl, 2)})

    # Compute exact breakevens via linear sign crossings
    breakevens: list[float] = []
    for i in range(len(curve) - 1):
        y1, y2 = curve[i]["pnl_lot"], curve[i + 1]["pnl_lot"]
        x1, x2 = curve[i]["spot"], curve[i + 1]["spot"]
        if y1 == 0:
            breakevens.append(round(x1, 1))
        elif (y1 < 0 < y2) or (y1 > 0 > y2):
            be = x1 + (0.0 - y1) * (x2 - x1) / (y2 - y1)
            breakevens.append(round(be, 1))

    ce_tail = sum((1 if lg["action"] == "BUY" else -1) * lg["total_qty"] for lg in norm_legs if lg["option_type"] == "CE")
    pe_tail = sum((1 if lg["action"] == "BUY" else -1) * lg["total_qty"] for lg in norm_legs if lg["option_type"] == "PE")
    unlimited_profit = (ce_tail > 0) or (pe_tail > 0)
    unlimited_loss = (ce_tail < 0) or (pe_tail < 0)

    max_pnl = max(pt["pnl_lot"] for pt in curve)
    min_pnl = min(pt["pnl_lot"] for pt in curve)
    max_profit_lot: float | str = "Unlimited" if unlimited_profit else round(max_pnl, 2)
    max_loss_lot: float | str = "Unlimited" if unlimited_loss else round(min_pnl, 2)

    if isinstance(max_loss_lot, (int, float)):
        risk_amount: float | str = 0.0 if max_loss_lot >= 0 else round(abs(max_loss_lot), 2)
    else:
        risk_amount = "Unlimited"
    reward_amount: float | str = round(max_profit_lot, 2) if isinstance(max_profit_lot, (int, float)) else "Unlimited"

    if isinstance(reward_amount, (int, float)) and isinstance(risk_amount, (int, float)):
        if risk_amount > 0:
            rr_text = f"1 : {reward_amount / risk_amount:.2f}"
        elif reward_amount > 0:
            rr_text = "Risk-Free Credit"
        else:
            rr_text = "0 : 0"
    elif risk_amount == "Unlimited" and isinstance(reward_amount, (int, float)):
        rr_text = f"Unl Risk : ₹{int(round(reward_amount)):,}"
    elif reward_amount == "Unlimited" and isinstance(risk_amount, (int, float)):
        rr_text = f"₹{int(round(risk_amount)):,} : Unl Reward"
    else:
        rr_text = "Unlimited : Unlimited"

    ref_spot = round(float(current_spot), 2) if (current_spot and current_spot > 0) else round((min_k + max_k) / 2.0, 2)
    return {
        "spot": ref_spot,
        "max_profit_lot": max_profit_lot,
        "max_loss_lot": max_loss_lot,
        "risk_amount": risk_amount,
        "reward_amount": reward_amount,
        "risk_reward_text": rr_text,
        "breakevens": breakevens,
        "curve": curve,
    }


def compute_trade_expenses(
    index_key: str,
    legs: list[dict[str, Any]],
    *,
    brokerage_per_order: float = 20.0,
) -> dict[str, Any]:
    """Calculate complete round-trip (Entry + Exit) Indian equity option charges.

    - Brokerage: ₹20 per single executed order for every strategy leg
      (1 entry order + 1 exit order per leg => ₹40 per leg for a complete trade).
    - STT: 0.15% on sell-side option premium turnover.
    - Exchange Transaction Charges: NSE 0.03503% | BSE 0.0325% on total turnover.
    - SEBI Turnover Fees: ₹10 per crore (0.0001%) on total turnover.
    - Stamp Duty: 0.003% (₹300 per crore) on buy-side turnover.
    - NSE IPFT: ₹0.01 per crore on NSE options total turnover (0 on BSE).
    - Integrated GST: 18% on (Brokerage + Exchange Txn + Clearing + SEBI + IPFT).
    """
    buy_turnover = 0.0
    sell_turnover = 0.0
    for lg in legs:
        tot_q = abs(int(lg.get("total_qty") or 0))
        if tot_q <= 0:
            continue
        entry_p = max(0.0, float(lg.get("entry_ltp") or 0.0))
        exit_p = max(0.0, float(lg.get("current_ltp") or lg.get("exit_ltp") or entry_p))
        act = str(lg.get("action") or "BUY").upper()
        if act == "BUY":
            buy_turnover += tot_q * entry_p
            sell_turnover += tot_q * exit_p
        else:
            sell_turnover += tot_q * entry_p
            buy_turnover += tot_q * exit_p

    buy_turnover = round(buy_turnover, 2)
    sell_turnover = round(sell_turnover, 2)
    total_turnover = round(buy_turnover + sell_turnover, 2)

    leg_count = len(legs)
    orders_count = leg_count * 2
    brokerage = round(float(brokerage_per_order) * orders_count, 2)

    exchange = "BSE" if str(index_key or "").upper() in ("SENSEX", "BANKEX") else "NSE"
    exch_rate = 0.000325 if exchange == "BSE" else 0.0003503
    exchange_txn_charges = round(total_turnover * exch_rate, 2)
    clearing_charges = 0.0
    central_gst = 0.0
    state_gst = 0.0
    sebi_charges = round(total_turnover * 0.000001, 2)
    ipft_charges = round(total_turnover * (0.000000001 if exchange == "NSE" else 0.0), 2)
    integrated_gst = round(
        (brokerage + exchange_txn_charges + clearing_charges + sebi_charges + ipft_charges) * 0.18,
        2,
    )
    stt = round(sell_turnover * 0.0015, 2)
    stamp_duty = round(buy_turnover * 0.00003, 2)

    total_expenses = round(
        brokerage
        + exchange_txn_charges
        + clearing_charges
        + central_gst
        + state_gst
        + integrated_gst
        + stt
        + sebi_charges
        + stamp_duty
        + ipft_charges,
        2,
    )

    return {
        "exchange": exchange,
        "leg_count": leg_count,
        "orders_count": orders_count,
        "brokerage_per_order": round(float(brokerage_per_order), 2),
        "buy_turnover": buy_turnover,
        "sell_turnover": sell_turnover,
        "total_turnover": total_turnover,
        "brokerage": brokerage,
        "exchange_txn_charges": exchange_txn_charges,
        "clearing_charges": clearing_charges,
        "central_gst": central_gst,
        "state_gst": state_gst,
        "integrated_gst": integrated_gst,
        "stt": stt,
        "sebi_charges": sebi_charges,
        "stamp_duty": stamp_duty,
        "ipft_charges": ipft_charges,
        "total_expenses": total_expenses,
    }


def consolidate_trade_expenses(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Consolidate brokerage and all Indian statutory charges across multiple trades."""
    keys = (
        "orders_count",
        "buy_turnover",
        "sell_turnover",
        "total_turnover",
        "brokerage",
        "exchange_txn_charges",
        "clearing_charges",
        "central_gst",
        "state_gst",
        "integrated_gst",
        "stt",
        "sebi_charges",
        "stamp_duty",
        "ipft_charges",
        "total_expenses",
    )
    totals: dict[str, float] = {k: 0.0 for k in keys}
    gross_pnl = 0.0
    for r in rows:
        exp = r.get("expenses") or {}
        for k in keys:
            totals[k] += float(exp.get(k) or 0.0)
        gross_pnl += float(r.get("pnl") or 0.0)

    out: dict[str, Any] = {
        "trades_count": len(rows),
        "orders_count": int(round(totals["orders_count"])),
    }
    for k in keys:
        if k == "orders_count":
            continue
        out[k] = round(totals[k], 2)
    out["statutory_total"] = round(out["total_expenses"] - out["brokerage"], 2)
    out["gross_pnl"] = round(gross_pnl, 2)
    out["net_pnl"] = round(gross_pnl - out["total_expenses"], 2)
    return out


@dataclass
class PaperLeg:
    symbol: str
    action: str  # "BUY" | "SELL"
    qty: int  # ratio multiplier
    total_qty: int
    strike: int
    option_type: str  # "CE" | "PE"
    entry_ltp: float
    exit_ltp: float = 0.0


@dataclass
class PaperPosition:
    id: str
    index_key: str
    strategy: str
    side: str
    strike: int
    width: int
    ratio: str
    lots: int
    lot_size: int
    product_type: str
    required_margin: float
    risk_reward_text: str
    net_credit_lot: float
    legs: list[PaperLeg] = field(default_factory=list)
    status: str = "OPEN"  # "OPEN" | "CLOSED"
    realized_pnl: float = 0.0
    opened_at: str = ""
    closed_at: str = ""
    notes: str = ""


class PaperPositionStore:
    """Persists paper option-combination positions and marks MTM against live quotes."""

    def __init__(self, path: Path = PAPER_POSITIONS_PATH) -> None:
        self._path = path
        self._positions: list[PaperPosition] = []
        self._load()

    def _load(self) -> None:
        if self._path.exists():
            try:
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                out: list[PaperPosition] = []
                for item in raw:
                    legs = [PaperLeg(**lg) for lg in item.get("legs", [])]
                    item_cp = {k: v for k, v in item.items() if k != "legs"}
                    out.append(PaperPosition(**item_cp, legs=legs))
                self._positions = out
                return
            except Exception:
                pass
        self._positions = []
        self._save()

    def _save(self) -> None:
        self._positions.sort(key=lambda p: p.opened_at, reverse=True)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            json.dumps([asdict(p) for p in self._positions], indent=2),
            encoding="utf-8",
        )

    def open_combination(
        self,
        payoff: dict[str, Any],
        *,
        product_type: str = "MARGIN",
        notes: str = "",
    ) -> PaperPosition:
        lot_size = int(payoff.get("lot_size") or 1)
        lots = int(payoff.get("lots") or 1)
        legs: list[PaperLeg] = []
        for lg in payoff.get("legs", []):
            qty_r = int(round(float(lg.get("qty") or 1)))
            tot_q = int(lg.get("total_qty") or (qty_r * lot_size * lots))
            legs.append(
                PaperLeg(
                    symbol=str(lg.get("symbol") or ""),
                    action="BUY" if lg.get("action") == "BUY" else "SELL",
                    qty=qty_r,
                    total_qty=tot_q,
                    strike=int(lg.get("strike") or 0),
                    option_type=str(lg.get("option_type") or "CE"),
                    entry_ltp=round(float(lg.get("ltp") or 0.0), 2),
                    exit_ltp=round(float(lg.get("ltp") or 0.0), 2),
                )
            )

        pos = PaperPosition(
            id=uuid.uuid4().hex[:10],
            index_key=str(payoff.get("index_key") or "NIFTY"),
            strategy=str(payoff.get("strategy") or "custom"),
            side=str(payoff.get("side") or "CE"),
            strike=int(payoff.get("strike") or 0),
            width=int(payoff.get("width") or 0),
            ratio=str(payoff.get("ratio") or "1:1"),
            lots=lots,
            lot_size=lot_size,
            product_type=product_type,
            required_margin=round(float(payoff.get("required_margin") or 0.0), 2),
            risk_reward_text=str(payoff.get("risk_reward_text") or "—"),
            net_credit_lot=round(float(payoff.get("net_credit_lot") or 0.0), 2),
            legs=legs,
            status="OPEN",
            realized_pnl=0.0,
            opened_at=datetime.now(IST).isoformat(),
            notes=notes,
        )
        self._positions.insert(0, pos)
        self._save()
        return pos

    def get_open_symbols(self) -> list[str]:
        syms: list[str] = []
        for p in self._positions:
            if p.status == "OPEN":
                for lg in p.legs:
                    if lg.symbol and ":" in lg.symbol:
                        syms.append(lg.symbol)
        return list(dict.fromkeys(syms))

    def mark_snapshot(
        self,
        live_quotes: dict[str, dict[str, Any]],
        *,
        spots_by_index: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        """Compute live unrealized/realized MTM and formatted rows for UI."""
        rows: list[dict[str, Any]] = []
        unrealized_total = 0.0
        realized_total = 0.0
        margin_deployed = 0.0
        open_count = 0

        for p in self._positions:
            legs_out: list[dict[str, Any]] = []
            pos_mtm = 0.0
            exec_price = 0.0
            curr_price = 0.0
            for lg in p.legs:
                if p.status == "OPEN":
                    q = live_quotes.get(lg.symbol) or {}
                    cur_ltp = float(q.get("ltp") or 0.0)
                    if cur_ltp <= 0:
                        cur_ltp = lg.entry_ltp
                else:
                    cur_ltp = lg.exit_ltp if lg.exit_ltp > 0 else lg.entry_ltp

                mult = 1.0 if lg.action == "BUY" else -1.0
                exec_price += mult * lg.qty * lg.entry_ltp
                curr_price += mult * lg.qty * cur_ltp
                leg_pnl = round((cur_ltp - lg.entry_ltp) * lg.total_qty * mult, 2)
                pos_mtm += leg_pnl
                legs_out.append(
                    {
                        "symbol": lg.symbol,
                        "action": lg.action,
                        "qty": lg.qty,
                        "total_qty": lg.total_qty,
                        "strike": lg.strike,
                        "option_type": lg.option_type,
                        "entry_ltp": round(lg.entry_ltp, 2),
                        "current_ltp": round(cur_ltp, 2),
                        "pnl": leg_pnl,
                    }
                )

            traded_qty = max(1, int(p.lots * p.lot_size))
            exec_price = round(exec_price, 2)
            curr_price = round(curr_price, 2)
            points_pnl = round(curr_price - exec_price, 2)
            pos_mtm = round(pos_mtm, 2)
            if p.status == "OPEN":
                open_count += 1
                unrealized_total += pos_mtm
                margin_deployed += p.required_margin
            else:
                pos_mtm = round(p.realized_pnl, 2)
                points_pnl = round(pos_mtm / traded_qty, 2)
                realized_total += p.realized_pnl

            spot_val = (spots_by_index or {}).get(p.index_key)
            payoff_meta = compute_legs_payoff_summary(legs_out, current_spot=spot_val)
            expenses = compute_trade_expenses(p.index_key, legs_out)
            rows.append(
                {
                    "id": p.id,
                    "index_key": p.index_key,
                    "strategy": p.strategy,
                    "side": p.side,
                    "strike": p.strike,
                    "width": p.width,
                    "ratio": p.ratio,
                    "lots": p.lots,
                    "lot_size": p.lot_size,
                    "traded_qty": traded_qty,
                    "executed_price": exec_price,
                    "current_price": curr_price,
                    "points_pnl": points_pnl,
                    "product_type": p.product_type,
                    "required_margin": round(p.required_margin, 2),
                    "risk_reward_text": p.risk_reward_text if p.risk_reward_text and p.risk_reward_text != "—" else payoff_meta["risk_reward_text"],
                    "net_credit_lot": round(p.net_credit_lot, 2),
                    "max_profit_lot": payoff_meta["max_profit_lot"],
                    "max_loss_lot": payoff_meta["max_loss_lot"],
                    "risk_amount": payoff_meta["risk_amount"],
                    "reward_amount": payoff_meta["reward_amount"],
                    "breakevens": payoff_meta["breakevens"],
                    "spot": payoff_meta["spot"],
                    "curve": payoff_meta["curve"],
                    "expenses": expenses,
                    "total_expenses": expenses["total_expenses"],
                    "net_pnl": round(pos_mtm - expenses["total_expenses"], 2),
                    "status": p.status,
                    "pnl": pos_mtm,
                    "opened_at": p.opened_at,
                    "closed_at": p.closed_at,
                    "entry_time": _fmt_ist_ts(p.opened_at),
                    "exit_time": _fmt_ist_ts(p.closed_at),
                    "legs": legs_out,
                }
            )

        return {
            "open_count": open_count,
            "total_count": len(rows),
            "unrealized_pnl": round(unrealized_total, 2),
            "realized_pnl": round(realized_total, 2),
            "total_pnl": round(unrealized_total + realized_total, 2),
            "total_expenses": round(sum(float(r.get("total_expenses") or 0.0) for r in rows), 2),
            "margin_deployed": round(margin_deployed, 2),
            "positions": rows,
        }

    def close_position(self, pos_id: str, live_quotes: dict[str, dict[str, Any]]) -> PaperPosition:
        target = next((p for p in self._positions if p.id == pos_id), None)
        if not target:
            raise KeyError(f"Paper position not found: {pos_id}")
        if target.status == "CLOSED":
            return target
        total_pnl = 0.0
        for lg in target.legs:
            q = live_quotes.get(lg.symbol) or {}
            cur_ltp = float(q.get("ltp") or 0.0)
            if cur_ltp <= 0:
                cur_ltp = lg.entry_ltp
            lg.exit_ltp = round(cur_ltp, 2)
            mult = 1.0 if lg.action == "BUY" else -1.0
            total_pnl += (cur_ltp - lg.entry_ltp) * lg.total_qty * mult
        target.realized_pnl = round(total_pnl, 2)
        target.status = "CLOSED"
        target.closed_at = datetime.now(IST).isoformat()
        self._save()
        return target

    def delete_position(self, pos_id: str) -> bool:
        before = len(self._positions)
        self._positions = [p for p in self._positions if p.id != pos_id]
        if len(self._positions) != before:
            self._save()
            return True
        return False


class LiveComboStore:
    """Tracks live FYERS option combinations with Paper-style MTM, legs, entry/exit times & sheet highlighting."""

    def __init__(self, path: Path = LIVE_COMBOS_PATH) -> None:
        self._path = path
        self._combos: list[dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        if self._path.exists():
            try:
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    self._combos = raw
                    return
            except Exception:
                pass
        self._combos = []

    def _save(self) -> None:
        self._combos.sort(key=lambda c: str(c.get("opened_at") or ""), reverse=True)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(self._combos, indent=2), encoding="utf-8")

    def add_combo(
        self,
        payoff: dict[str, Any],
        *,
        owner: str = "",
        product_type: str = "MARGIN",
        order_type: str = "MARKET",
        results: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        lot_size = int(payoff.get("lot_size") or 1)
        lots = int(payoff.get("lots") or 1)
        res_by_sym: dict[str, dict[str, Any]] = {}
        for r in results or []:
            s = str(r.get("symbol") or "").strip()
            if s:
                res_by_sym[s] = r

        legs_saved: list[dict[str, Any]] = []
        for lg in payoff.get("legs", []):
            sym = str(lg.get("symbol") or "")
            qty_r = int(round(float(lg.get("qty") or 1)))
            tot_q = int(lg.get("total_qty") or (qty_r * lot_size * lots))
            ltp_val = round(float(lg.get("ltp") or 0.0), 2)
            r_info = res_by_sym.get(sym, {})
            legs_saved.append(
                {
                    "symbol": sym,
                    "action": "BUY" if lg.get("action") == "BUY" else "SELL",
                    "qty": qty_r,
                    "total_qty": tot_q,
                    "strike": int(lg.get("strike") or 0),
                    "option_type": str(lg.get("option_type") or "CE"),
                    "entry_ltp": ltp_val,
                    "exit_ltp": ltp_val,
                    "order_id": str(r_info.get("order_id") or ""),
                    "order_status": str(r_info.get("status") or ""),
                }
            )

        entry = {
            "id": uuid.uuid4().hex[:10],
            "owner": owner,
            "index_key": str(payoff.get("index_key") or "NIFTY"),
            "strategy": str(payoff.get("strategy") or "custom"),
            "side": str(payoff.get("side") or "CE"),
            "strike": int(payoff.get("strike") or 0),
            "width": int(payoff.get("width") or 0),
            "ratio": str(payoff.get("ratio") or "1:1"),
            "lots": lots,
            "lot_size": lot_size,
            "product_type": product_type,
            "order_type": order_type,
            "required_margin": round(float(payoff.get("required_margin") or 0.0), 2),
            "risk_reward_text": str(payoff.get("risk_reward_text") or "—"),
            "net_credit_lot": round(float(payoff.get("net_credit_lot") or 0.0), 2),
            "symbols": [str(l.get("symbol") or "") for l in payoff.get("legs", []) if l.get("symbol")],
            "legs": legs_saved,
            "status": "OPEN",
            "realized_pnl": 0.0,
            "opened_at": datetime.now(IST).isoformat(),
            "closed_at": "",
        }
        self._combos.insert(0, entry)
        self._save()
        return entry

    def get_combo(self, combo_id: str) -> dict[str, Any] | None:
        return next((c for c in self._combos if c.get("id") == combo_id), None)

    def get_open_symbols(self, *, owner: str | None = None) -> list[str]:
        syms: list[str] = []
        for c in self._combos:
            if str(c.get("status") or "OPEN") != "OPEN":
                continue
            if owner is not None and str(c.get("owner") or "") != owner:
                continue
            for lg in c.get("legs") or []:
                s = str(lg.get("symbol") or "")
                if s and ":" in s:
                    syms.append(s)
            for s in c.get("symbols") or []:
                if s and ":" in s:
                    syms.append(s)
        return list(dict.fromkeys(syms))

    def mark_snapshot(
        self,
        live_quotes: dict[str, dict[str, Any]],
        live_positions: list[dict[str, Any]] | None = None,
        *,
        owner: str | None = None,
        spots_by_index: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        pos_by_sym: dict[str, dict[str, Any]] = {}
        for p in live_positions or []:
            sym = str(p.get("symbol") or "")
            if sym:
                pos_by_sym[sym] = p

        rows: list[dict[str, Any]] = []
        unrealized_total = 0.0
        realized_total = 0.0
        margin_deployed = 0.0
        open_count = 0

        for c in self._combos:
            if owner is not None and str(c.get("owner") or "") != owner:
                continue
            status = str(c.get("status") or "OPEN")
            lots = max(1, int(c.get("lots") or 1))
            lot_size = max(1, int(c.get("lot_size") or 1))
            traded_qty = max(1, lots * lot_size)
            legs_out: list[dict[str, Any]] = []
            pos_mtm = 0.0
            exec_price = 0.0
            curr_price = 0.0

            for lg in c.get("legs") or []:
                sym = str(lg.get("symbol") or "")
                act = "BUY" if lg.get("action") == "BUY" else "SELL"
                qty_r = int(lg.get("qty") or 1)
                tot_q = int(lg.get("total_qty") or (qty_r * traded_qty))
                entry_ltp = float(lg.get("entry_ltp") or 0.0)
                if status == "OPEN":
                    fp_pos = pos_by_sym.get(sym) or {}
                    q = live_quotes.get(sym) or {}
                    cur_ltp = float(fp_pos.get("ltp") or q.get("ltp") or 0.0)
                    if cur_ltp <= 0:
                        cur_ltp = entry_ltp
                else:
                    exit_ltp = float(lg.get("exit_ltp") or 0.0)
                    cur_ltp = exit_ltp if exit_ltp > 0 else entry_ltp

                mult = 1.0 if act == "BUY" else -1.0
                exec_price += mult * qty_r * entry_ltp
                curr_price += mult * qty_r * cur_ltp
                leg_pnl = round((cur_ltp - entry_ltp) * tot_q * mult, 2)
                pos_mtm += leg_pnl
                legs_out.append(
                    {
                        "symbol": sym,
                        "action": act,
                        "qty": qty_r,
                        "total_qty": tot_q,
                        "strike": int(lg.get("strike") or 0),
                        "option_type": str(lg.get("option_type") or "CE"),
                        "entry_ltp": round(entry_ltp, 2),
                        "current_ltp": round(cur_ltp, 2),
                        "pnl": leg_pnl,
                        "order_id": str(lg.get("order_id") or ""),
                        "order_status": str(lg.get("order_status") or ""),
                    }
                )

            exec_price = round(exec_price, 2)
            curr_price = round(curr_price, 2)
            points_pnl = round(curr_price - exec_price, 2)
            pos_mtm = round(pos_mtm, 2)
            req_margin = round(float(c.get("required_margin") or 0.0), 2)
            if status == "OPEN":
                open_count += 1
                unrealized_total += pos_mtm
                margin_deployed += req_margin
            else:
                pos_mtm = round(float(c.get("realized_pnl") or pos_mtm), 2)
                points_pnl = round(pos_mtm / traded_qty, 2)
                realized_total += pos_mtm

            opened_at = str(c.get("opened_at") or "")
            closed_at = str(c.get("closed_at") or "")
            idx_k = str(c.get("index_key") or "NIFTY")
            payoff_meta = compute_legs_payoff_summary(legs_out, current_spot=(spots_by_index or {}).get(idx_k))
            expenses = compute_trade_expenses(idx_k, legs_out)
            saved_rr = str(c.get("risk_reward_text") or "")
            rows.append(
                {
                    "id": str(c.get("id") or ""),
                    "index_key": idx_k,
                    "strategy": str(c.get("strategy") or "custom"),
                    "side": str(c.get("side") or "CE"),
                    "strike": int(c.get("strike") or 0),
                    "width": int(c.get("width") or 0),
                    "ratio": str(c.get("ratio") or "1:1"),
                    "lots": lots,
                    "lot_size": lot_size,
                    "traded_qty": traded_qty,
                    "executed_price": exec_price,
                    "current_price": curr_price,
                    "points_pnl": points_pnl,
                    "product_type": str(c.get("product_type") or "MARGIN"),
                    "order_type": str(c.get("order_type") or "MARKET"),
                    "required_margin": req_margin,
                    "risk_reward_text": saved_rr if saved_rr and saved_rr != "—" else payoff_meta["risk_reward_text"],
                    "net_credit_lot": round(float(c.get("net_credit_lot") or 0.0), 2),
                    "max_profit_lot": payoff_meta["max_profit_lot"],
                    "max_loss_lot": payoff_meta["max_loss_lot"],
                    "risk_amount": payoff_meta["risk_amount"],
                    "reward_amount": payoff_meta["reward_amount"],
                    "breakevens": payoff_meta["breakevens"],
                    "spot": payoff_meta["spot"],
                    "curve": payoff_meta["curve"],
                    "expenses": expenses,
                    "total_expenses": expenses["total_expenses"],
                    "net_pnl": round(pos_mtm - expenses["total_expenses"], 2),
                    "status": status,
                    "pnl": pos_mtm,
                    "opened_at": opened_at,
                    "closed_at": closed_at,
                    "entry_time": _fmt_ist_ts(opened_at),
                    "exit_time": _fmt_ist_ts(closed_at),
                    "legs": legs_out,
                }
            )

        return {
            "open_count": open_count,
            "total_count": len(rows),
            "unrealized_pnl": round(unrealized_total, 2),
            "realized_pnl": round(realized_total, 2),
            "total_pnl": round(unrealized_total + realized_total, 2),
            "total_expenses": round(sum(float(r.get("total_expenses") or 0.0) for r in rows), 2),
            "margin_deployed": round(margin_deployed, 2),
            "combos": rows,
        }

    def close_combo(
        self,
        combo_id: str,
        live_quotes: dict[str, dict[str, Any]] | None = None,
        live_positions: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        target = self.get_combo(combo_id)
        if not target:
            raise KeyError(f"Live combination not found: {combo_id}")
        if str(target.get("status") or "OPEN") == "CLOSED":
            return target

        pos_by_sym = {str(p.get("symbol") or ""): p for p in (live_positions or []) if p.get("symbol")}
        total_pnl = 0.0
        for lg in target.get("legs") or []:
            sym = str(lg.get("symbol") or "")
            fp_pos = pos_by_sym.get(sym) or {}
            q = (live_quotes or {}).get(sym) or {}
            entry_ltp = float(lg.get("entry_ltp") or 0.0)
            cur_ltp = float(fp_pos.get("ltp") or q.get("ltp") or 0.0)
            if cur_ltp <= 0:
                cur_ltp = entry_ltp
            lg["exit_ltp"] = round(cur_ltp, 2)
            mult = 1.0 if lg.get("action") == "BUY" else -1.0
            total_pnl += (cur_ltp - entry_ltp) * int(lg.get("total_qty") or 0) * mult

        target["realized_pnl"] = round(total_pnl, 2)
        target["status"] = "CLOSED"
        target["closed_at"] = datetime.now(IST).isoformat()
        self._save()
        return target

    def delete_combo(self, combo_id: str) -> bool:
        before = len(self._combos)
        self._combos = [c for c in self._combos if c.get("id") != combo_id]
        if len(self._combos) != before:
            self._save()
            return True
        return False

    def sync_with_live_positions(self, live_positions: list[dict[str, Any]], *, prune_closed: bool = True) -> list[dict[str, Any]]:
        if prune_closed:
            open_syms = {str(p.get("symbol") or "") for p in live_positions if int(p.get("net_qty") or 0) != 0}
            pos_by_sym = {str(p.get("symbol") or ""): p for p in live_positions if p.get("symbol")}
            changed = False
            for c in self._combos:
                if str(c.get("status") or "OPEN") != "OPEN":
                    continue
                c_syms = c.get("symbols") or [str(lg.get("symbol") or "") for lg in (c.get("legs") or []) if lg.get("symbol")]
                if c_syms and not any(s in open_syms for s in c_syms):
                    total_pnl = 0.0
                    for lg in c.get("legs") or []:
                        sym = str(lg.get("symbol") or "")
                        fp_pos = pos_by_sym.get(sym) or {}
                        entry_ltp = float(lg.get("entry_ltp") or 0.0)
                        cur_ltp = float(fp_pos.get("ltp") or 0.0) or entry_ltp
                        lg["exit_ltp"] = round(cur_ltp, 2)
                        mult = 1.0 if lg.get("action") == "BUY" else -1.0
                        total_pnl += (cur_ltp - entry_ltp) * int(lg.get("total_qty") or 0) * mult
                    c["realized_pnl"] = round(total_pnl, 2)
                    c["status"] = "CLOSED"
                    c["closed_at"] = datetime.now(IST).isoformat()
                    changed = True
            if changed:
                self._save()
        return [c for c in self._combos if str(c.get("status") or "OPEN") == "OPEN"]

    def clear_by_position_id(self, position_id: str | None) -> None:
        now_iso = datetime.now(IST).isoformat()
        changed = False
        if not position_id:
            for c in self._combos:
                if str(c.get("status") or "OPEN") == "OPEN":
                    c["status"] = "CLOSED"
                    c["closed_at"] = now_iso
                    changed = True
            if changed:
                self._save()
            return
        sym = position_id.rsplit("-", 1)[0]
        for c in self._combos:
            if sym in (c.get("symbols") or []) and str(c.get("status") or "OPEN") == "OPEN":
                c["status"] = "CLOSED"
                c["closed_at"] = now_iso
                changed = True
        if changed:
            self._save()

    def export_combos(self) -> list[dict[str, Any]]:
        return [dict(c) for c in self._combos]

    def merge_combos(self, records: list[dict[str, Any]]) -> bool:
        by_id = {str(c.get("id") or ""): c for c in self._combos if c.get("id")}
        changed = False
        for rec in records or []:
            if not isinstance(rec, dict):
                continue
            cid = str(rec.get("id") or "").strip()
            if not cid:
                continue
            cur = by_id.get(cid)
            if not cur:
                self._combos.append(dict(rec))
                by_id[cid] = self._combos[-1]
                changed = True
            elif str(cur.get("status") or "OPEN") == "OPEN" and str(rec.get("status") or "") == "CLOSED":
                cur.update(rec)
                changed = True
        if changed:
            self._save()
        return changed
