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

    def mark_snapshot(self, live_quotes: dict[str, dict[str, Any]]) -> dict[str, Any]:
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
                    "risk_reward_text": p.risk_reward_text,
                    "net_credit_lot": round(p.net_credit_lot, 2),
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
    """Tracks recently placed live FYERS option combinations for sheet highlighting until squared off."""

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
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(self._combos, indent=2), encoding="utf-8")

    def add_combo(self, payoff: dict[str, Any], *, owner: str = "") -> dict[str, Any]:
        entry = {
            "id": uuid.uuid4().hex[:10],
            "owner": owner,
            "index_key": str(payoff.get("index_key") or "NIFTY"),
            "strategy": str(payoff.get("strategy") or "custom"),
            "side": str(payoff.get("side") or "CE"),
            "strike": int(payoff.get("strike") or 0),
            "width": int(payoff.get("width") or 0),
            "ratio": str(payoff.get("ratio") or "1:1"),
            "lots": int(payoff.get("lots") or 1),
            "symbols": [str(l.get("symbol") or "") for l in payoff.get("legs", []) if l.get("symbol")],
            "opened_at": datetime.now(IST).isoformat(),
        }
        self._combos.insert(0, entry)
        self._save()
        return entry

    def sync_with_live_positions(self, live_positions: list[dict[str, Any]], *, prune_closed: bool = True) -> list[dict[str, Any]]:
        if prune_closed:
            open_syms = {str(p.get("symbol") or "") for p in live_positions if int(p.get("net_qty") or 0) != 0}
            kept = [c for c in self._combos if any(s in open_syms for s in c.get("symbols", []))]
            if len(kept) != len(self._combos):
                self._combos = kept
                self._save()
        return list(self._combos)

    def clear_by_position_id(self, position_id: str | None) -> None:
        if not position_id:
            self._combos = []
            self._save()
            return
        sym = position_id.rsplit("-", 1)[0]
        self._combos = [c for c in self._combos if sym not in c.get("symbols", [])]
        self._save()
