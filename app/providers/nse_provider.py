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


NSE_INDEX_NAME_MAP = {
    "NIFTY": "NIFTY 50",
    "BANKNIFTY": "NIFTY BANK",
    "FINNIFTY": "NIFTY FIN SERVICE",
    "MIDCPNIFTY": "NIFTY MIDCAP SELECT",
}


class NSEPublicProvider:
    """Lightweight async fetcher for NSE option-chain-v3 & allIndices endpoints."""

    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None
        self._cookies_warmed_at: datetime | None = None
        self._indices_cache: tuple[datetime, dict[str, dict[str, Any]]] | None = None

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

    async def _fetch_indices_meta(self, client: httpx.AsyncClient) -> dict[str, dict[str, Any]]:
        now = datetime.now(IST)
        if self._indices_cache and (now - self._indices_cache[0]).total_seconds() < 8.0:
            return self._indices_cache[1]
        out: dict[str, dict[str, Any]] = {}
        try:
            r = await client.get("https://www.nseindia.com/api/allIndices")
            if r.status_code == 200:
                for row in r.json().get("data", []):
                    sym = str(row.get("indexSymbol") or row.get("index") or "").strip().upper()
                    if sym:
                        out[sym] = row
                self._indices_cache = (now, out)
        except Exception:
            pass
        return out

    async def fetch_chain(
        self,
        index_key: str,
        expiry_token: str | None = None,
    ) -> OptionChainSnapshot:
        spec = INDICES[index_key]
        if spec.exchange != "NSE":
            raise ValueError(f"{index_key} is a {spec.exchange} index; use Fyers API for BSE indices.")

        client = await self._ensure_client()
        contract_res = await client.get(
            f"https://www.nseindia.com/api/option-chain-contract-info?symbol={spec.nse_symbol}"
        )
        if contract_res.status_code != 200:
            raise RuntimeError(f"NSE contract-info returned HTTP {contract_res.status_code}")
        expiry_dates: list[str] = (contract_res.json() or {}).get("expiryDates", [])
        if not expiry_dates:
            raise RuntimeError("NSE returned empty expiryDates")

        now_ist = datetime.now(IST)
        today_date = now_ist.date()
        expiries: list[ExpiryInfo] = []
        for d_str in expiry_dates[:4]:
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

        v3_url = (
            f"https://www.nseindia.com/api/option-chain-v3"
            f"?type=Indices&symbol={spec.nse_symbol}&expiry={chosen.token}"
        )
        resp = await client.get(v3_url)
        if resp.status_code != 200:
            raise RuntimeError(f"NSE option-chain-v3 returned HTTP {resp.status_code}")
        payload: dict[str, Any] = resp.json()
        records = payload.get("records", {})
        data_rows: list[dict[str, Any]] = records.get("data", [])

        idx_meta = await self._fetch_indices_meta(client)
        mapped_idx_name = NSE_INDEX_NAME_MAP.get(index_key.upper(), "")
        idx_info = idx_meta.get(mapped_idx_name, {})
        vix_info = idx_meta.get("INDIA VIX", {})

        spot = float(idx_info.get("last") or records.get("underlyingValue") or spec.default_spot)
        spot_chg = float(idx_info.get("variation") or 0.0)
        spot_chg_pct = float(idx_info.get("percentChange") or 0.0)
        vix_val = float(vix_info.get("last") or 0.0)
        vix_chg = float(vix_info.get("variation") or 0.0)
        vix_chg_pct = float(vix_info.get("percentChange") or 0.0)

        strikes: dict[int, StrikeData] = {}
        total_ce_oi = 0
        total_pe_oi = 0

        for item in data_rows:
            k = int(round(float(item.get("strikePrice", 0))))
            if k <= 0:
                continue
            ce = item.get("CE") or {}
            pe = item.get("PE") or {}
            ce_oi = int(ce.get("openInterest") or 0)
            pe_oi = int(pe.get("openInterest") or 0)
            total_ce_oi += ce_oi
            total_pe_oi += pe_oi
            ce_ltp = float(ce.get("lastPrice") or 0.0)
            pe_ltp = float(pe.get("lastPrice") or 0.0)
            strikes[k] = StrikeData(
                strike=k,
                call_ltp=ce_ltp,
                put_ltp=pe_ltp,
                call_bid=float(ce.get("buyPrice1") or ce_ltp),
                call_ask=float(ce.get("sellPrice1") or ce_ltp),
                put_bid=float(pe.get("buyPrice1") or pe_ltp),
                put_ask=float(pe.get("sellPrice1") or pe_ltp),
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

        cur_straddle = atm_straddle
        nxt_straddle = 0.0
        if len(expiries) >= 2:
            try:
                nxt_res = await client.get(
                    f"https://www.nseindia.com/api/option-chain-v3?type=Indices&symbol={spec.nse_symbol}&expiry={expiries[1].token}"
                )
                if nxt_res.status_code == 200:
                    for item in (nxt_res.json().get("records") or {}).get("data", []):
                        if int(round(float(item.get("strikePrice", 0)))) == atm:
                            ce = item.get("CE") or {}
                            pe = item.get("PE") or {}
                            nxt_straddle = round(
                                float(ce.get("lastPrice") or 0.0) + float(pe.get("lastPrice") or 0.0), 2
                            )
                            break
            except Exception:
                pass
        diff_straddle = round(nxt_straddle - cur_straddle, 2) if nxt_straddle else 0.0

        return OptionChainSnapshot(
            index_key=index_key,
            exchange=spec.exchange,
            spot=round(spot, 2),
            change=round(spot_chg, 2),
            change_pct=round(spot_chg_pct, 2),
            atm_strike=atm,
            atm_straddle=atm_straddle,
            dte=chosen.dte,
            step=spec.step,
            lot_size=spec.lot_size,
            vix=round(vix_val, 2),
            vix_chg=round(vix_chg, 2),
            vix_chg_pct=round(vix_chg_pct, 2),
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
