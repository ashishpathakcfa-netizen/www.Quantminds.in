"""Trading Journal persistence, Tradebook heatmap, monthly calendar, and statistics."""

from __future__ import annotations

import calendar
import json
import uuid
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.config import BASE_DIR

IST = timezone(timedelta(hours=5, minutes=30))
JOURNAL_PATH = BASE_DIR / "trading_journal.json"


@dataclass
class TradeEntry:
    id: str
    date: str  # YYYY-MM-DD
    symbol: str
    strategy: str
    side: str  # BUY | SELL | LONG | SHORT
    qty: int
    entry_price: float
    exit_price: float
    pnl: float
    notes: str = ""
    created_at: str = ""
    entry_time: str = ""
    exit_time: str = ""


class TradingJournalStore:
    """Persists trades to JSON and computes Tradebook, Calendar, and Statistics."""

    def __init__(self, path: Path = JOURNAL_PATH) -> None:
        self._path = path
        self._trades: list[TradeEntry] = []
        self._load()

    def _load(self) -> None:
        if self._path.exists():
            try:
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                self._trades = [TradeEntry(**t) for t in raw]
                return
            except Exception:
                pass
        self._trades = []
        self._save()

    def _save(self) -> None:
        self._trades.sort(key=lambda t: (t.date, t.created_at), reverse=True)
        self._path.write_text(
            json.dumps([asdict(t) for t in self._trades], indent=2),
            encoding="utf-8",
        )

    def add_trade(self, payload: dict[str, Any]) -> TradeEntry:
        t_date = str(payload.get("date") or datetime.now(IST).strftime("%Y-%m-%d")).strip()
        # Validate YYYY-MM-DD
        datetime.strptime(t_date, "%Y-%m-%d")
        symbol = str(payload.get("symbol") or "NIFTY").strip().upper()
        strategy = str(payload.get("strategy") or "Custom").strip()
        side = str(payload.get("side") or "BUY").strip().upper()
        qty = max(1, int(payload.get("qty") or 1))
        entry_p = float(payload.get("entry_price") or 0.0)
        exit_p = float(payload.get("exit_price") or 0.0)

        if payload.get("pnl") is not None and payload.get("pnl") != "":
            pnl = round(float(payload["pnl"]), 2)
        else:
            mult = 1 if side in ("BUY", "LONG") else -1
            pnl = round((exit_p - entry_p) * qty * mult, 2)

        entry_time = str(payload.get("entry_time") or "").strip()
        if not entry_time:
            entry_time = datetime.now(IST).strftime("%d %b %I:%M:%S %p")
        exit_time = str(payload.get("exit_time") or "").strip()

        entry = TradeEntry(
            id=uuid.uuid4().hex[:10],
            date=t_date,
            symbol=symbol,
            strategy=strategy,
            side=side,
            qty=qty,
            entry_price=round(entry_p, 2),
            exit_price=round(exit_p, 2),
            pnl=pnl,
            notes=str(payload.get("notes") or "").strip(),
            created_at=datetime.now(IST).isoformat(),
            entry_time=entry_time,
            exit_time=exit_time,
        )
        self._trades.append(entry)
        self._save()
        return entry

    def update_paper_trade_exit(
        self,
        pos_id: str,
        *,
        exit_price: float,
        exit_time: str,
        pnl: float,
        notes: str | None = None,
    ) -> TradeEntry | None:
        return self._update_tagged_trade_exit(
            f"[PAPER #{pos_id}]",
            exit_price=exit_price,
            exit_time=exit_time,
            pnl=pnl,
            notes=notes,
        )

    def update_live_trade_exit(
        self,
        combo_id: str,
        *,
        exit_price: float,
        exit_time: str,
        pnl: float,
        notes: str | None = None,
    ) -> TradeEntry | None:
        return self._update_tagged_trade_exit(
            f"[FYERS LIVE #{combo_id}]",
            exit_price=exit_price,
            exit_time=exit_time,
            pnl=pnl,
            notes=notes,
        )

    def _update_tagged_trade_exit(
        self,
        tag: str,
        *,
        exit_price: float,
        exit_time: str,
        pnl: float,
        notes: str | None = None,
    ) -> TradeEntry | None:
        for t in self._trades:
            if tag in (t.notes or ""):
                t.exit_price = round(float(exit_price), 2)
                t.exit_time = exit_time
                t.pnl = round(float(pnl), 2)
                if notes:
                    t.notes = notes
                self._save()
                return t
        return None

    def delete_trade(self, trade_id: str) -> bool:
        before = len(self._trades)
        self._trades = [t for t in self._trades if t.id != trade_id]
        if len(self._trades) != before:
            self._save()
            return True
        return False

    def get_summary(
        self,
        from_date: str | None = None,
        to_date: str | None = None,
        year: int | None = None,
        month: int | None = None,
    ) -> dict[str, Any]:
        now_ist = datetime.now(IST).date()
        yr = year or now_ist.year
        mo = month or now_ist.month

        filtered = self._trades
        if from_date:
            filtered = [t for t in filtered if t.date >= from_date]
        if to_date:
            filtered = [t for t in filtered if t.date <= to_date]

        total_trades = len(filtered)
        total_pnl = round(sum(t.pnl for t in filtered), 2) if total_trades else None

        wins = [t.pnl for t in filtered if t.pnl > 0]
        losses = [t.pnl for t in filtered if t.pnl < 0]

        biggest_win = round(max(wins), 2) if wins else None
        biggest_loss = round(min(losses), 2) if losses else None
        avg_winner = round(sum(wins) / len(wins), 2) if wins else None
        avg_loser = round(sum(losses) / len(losses), 2) if losses else None
        avg_pnl = round(total_pnl / total_trades, 2) if (total_pnl is not None and total_trades) else None

        if avg_winner is not None and avg_loser is not None and avg_loser != 0:
            risk_reward = round(avg_winner / abs(avg_loser), 2)
        else:
            risk_reward = None

        win_rate = round((len(wins) / total_trades) * 100.0, 1) if total_trades else None

        # Aggregate daily P&L across filtered trades (for Tradebook & Calendar)
        daily_map: dict[str, dict[str, Any]] = {}
        for t in filtered:
            bucket = daily_map.setdefault(t.date, {"date": t.date, "pnl": 0.0, "count": 0})
            bucket["pnl"] = round(bucket["pnl"] + t.pnl, 2)
            bucket["count"] += 1

        # Yearly Tradebook months (Jan..Dec of yr)
        tradebook_months: list[dict[str, Any]] = []
        month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sept", "Oct", "Nov", "Dec"]
        for m_idx in range(1, 13):
            _, days_in_m = calendar.monthrange(yr, m_idx)
            days: list[dict[str, Any]] = []
            for d_num in range(1, days_in_m + 1):
                dt = date(yr, m_idx, d_num)
                iso = dt.isoformat()
                info = daily_map.get(iso)
                days.append(
                    {
                        "date": iso,
                        "weekday": dt.weekday(),  # 0=Mon..6=Sun
                        "pnl": info["pnl"] if info else None,
                        "count": info["count"] if info else 0,
                    }
                )
            tradebook_months.append(
                {"month": m_idx, "label": month_names[m_idx - 1], "days": days}
            )

        # Monthly calendar (yr, mo)
        first_wd, days_in_mo = calendar.monthrange(yr, mo)
        cal_days: list[dict[str, Any]] = []
        for d_num in range(1, days_in_mo + 1):
            iso = date(yr, mo, d_num).isoformat()
            info = daily_map.get(iso)
            cal_days.append(
                {
                    "day": d_num,
                    "date": iso,
                    "pnl": info["pnl"] if info else None,
                    "count": info["count"] if info else 0,
                }
            )

        return {
            "year": yr,
            "month": mo,
            "month_label": f"{calendar.month_name[mo]} {yr}",
            "first_weekday": first_wd,  # 0=Mon..6=Sun
            "calendar_days": cal_days,
            "tradebook_months": tradebook_months,
            "statistics": {
                "total_pnl": total_pnl,
                "total_trades": total_trades if total_trades else None,
                "win_rate": win_rate,
                "biggest_win": biggest_win,
                "biggest_loss": biggest_loss,
                "avg_winner": avg_winner,
                "avg_loser": avg_loser,
                "risk_to_reward": risk_reward,
                "avg_pnl": avg_pnl,
            },
            "trades": [asdict(t) for t in filtered],
        }
