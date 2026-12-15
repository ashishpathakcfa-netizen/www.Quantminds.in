"""Optional NSE India public option chain fallback (for NSE indices when Fyers is offline)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.config import INDICES
from app.strategies import ExpiryInfo, OptionChainSnapshot, StrikeData

IST = timezone(timedelta(hours=5, minutes=30))

NSE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.com/option-chain",
}


class NSEPublicProvider:
    """Lightweight async fetcher for NSE option-chain-indices endpoint."""

    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None
        self._cookies_warmed_at: datetime | None = None

    async def _ensure_client(self) -> httpx.AsyncClient:
        now = datetime.now(IST)
        if self._client is None:
            self._client = httpx.AsyncClient(headers=NSE_HEADERS, timeout=8.0, follow_redirects=True)
        if (
            self._cookies_warmed_at is None
            or (now - self._cookies_warmed_at).total_seconds() > 240
        ):
            await self._client.get("https://www.nseindia.com/option-chain")
            self._cookies_warmed_at = now
        return self._client

    async def fetch_chain(
        self,
        index_key: str,
        expiry_token: str | None = None,
    ) -> OptionChainSnapshot:
        spec = INDICES[index_key]
        if spec.exchange != "NSE":
            raise ValueError(f"{index_key} is a {spec.exchange} index; use Fyers API for BSE indices.")

        client = await self._ensure_client()
        url = f"https://www.nseindia.com/api/option-chain-indices?symbol={spec.nse_symbol}"
        resp = await client.get(url)
        if resp.status_code != 200:
            raise RuntimeError(f"NSE returned HTTP {resp.status_code}")
        payload: dict[str, Any] = resp.json()
        records = payload.get("records", {})
        expiry_dates: list[str] = records.get("expiryDates", [])
        if not expiry_dates:
            raise RuntimeError("NSE returned empty expiryDates")

        now_ist = datetime.now(IST)
        today_date = now_ist.date()
        expiries: list[ExpiryInfo] = []
        for idx_e, d_str in enumerate(expiry_dates[:4]):
            dte = 0
            label = d_str
            try:
                dt = datetime.strptime(d_str, "%d-%b-%Y").date()
                dte = max(0, (dt - today_date).days)
                label = f"{dt.strftime('%d %b')} - {dte}d"
            except Exception:
                pass
            expiries.append(ExpiryInfo(label=label, dte=dte, token=d_str, flag="W"))

        chosen = expiries[0]
        if expiry_token:
            for e in expiries:
                if e.token == expiry_token or e.label == expiry_token:
                    chosen = e
                    break

        spot = float(records.get("underlyingValue") or spec.default_spot)
        strikes: dict[int, StrikeData] = {}
        total_ce_oi = 0
        total_pe_oi = 0

        for item in records.get("data", []):
            if item.get("expiryDate") != chosen.token:
                continue
            k = int(round(float(item.get("strikePrice", 0))))
            if k <= 0:
                continue
            ce = item.get("CE") or {}
            pe = item.get("PE") or {}
            ce_oi = int(ce.get("openInterest") or 0)
            pe_oi = int(pe.get("openInterest") or 0)
            total_ce_oi += ce_oi
            total_pe_oi += pe_oi
            strikes[k] = StrikeData(
                strike=k,
                call_ltp=float(ce.get("lastPrice") or 0.0),
                put_ltp=float(pe.get("lastPrice") or 0.0),
                call_oi=ce_oi,
                put_oi=pe_oi,
                call_oich=int(ce.get("changeinOpenInterest") or 0),
                put_oich=int(pe.get("changeinOpenInterest") or 0),
                call_iv=float(ce.get("impliedVolatility") or 0.0),
                put_iv=float(pe.get("impliedVolatility") or 0.0),
                call_volume=int(ce.get("totalTradedVolume") or 0),
                put_volume=int(pe.get("totalTradedVolume") or 0),
                call_symbol=f"NSE:{spec.key}{chosen.token}{k}CE",
                put_symbol=f"NSE:{spec.key}{chosen.token}{k}PE",
            )

        atm = min(strikes.keys(), key=lambda x: abs(x - spot)) if strikes else int(round(spot / spec.step) * spec.step)
        atm_row = strikes.get(atm)
        atm_straddle = atm_row.straddle if atm_row else 0.0

        def _exp_straddle(exp_tok: str) -> float:
            for item in records.get("data", []):
                if item.get("expiryDate") == exp_tok and int(round(float(item.get("strikePrice", 0)))) == atm:
                    ce = item.get("CE") or {}
                    pe = item.get("PE") or {}
                    return round(float(ce.get("lastPrice") or 0.0) + float(pe.get("lastPrice") or 0.0), 2)
            return 0.0

        cur_straddle = _exp_straddle(expiries[0].token) if len(expiries) >= 1 else atm_straddle
        nxt_straddle = _exp_straddle(expiries[1].token) if len(expiries) >= 2 else 0.0
        diff_straddle = round(nxt_straddle - cur_straddle, 2) if nxt_straddle else 0.0

        return OptionChainSnapshot(
            index_key=index_key,
            exchange=spec.exchange,
            spot=round(spot, 2),
            change=0.0,
            change_pct=0.0,
            atm_strike=atm,
            atm_straddle=atm_straddle,
            dte=chosen.dte,
            step=spec.step,
            lot_size=spec.lot_size,
            vix=0.0,
            pcr=round(total_pe_oi / max(1, total_ce_oi), 2),
            selected_expiry=chosen.label,
            current_straddle=cur_straddle,
            next_straddle=nxt_straddle,
            straddle_diff=diff_straddle,
            expiries=expiries,
            strikes=strikes,
            source="nse",
            timestamp=now_ist.strftime("%I:%M:%S %p"),
            market_open=True,
        )
