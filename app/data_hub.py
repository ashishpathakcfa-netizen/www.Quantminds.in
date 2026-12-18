"""Centralized live data hub enforcing strict Fyers-only mode when configured."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any

from app.config import INDEX_ORDER, INDICES, RuntimeConfig
from app.providers.fyers_provider import FyersProvider
from app.providers.nse_provider import NSEPublicProvider
from app.providers.simulator import MarketSimulator
from app.sectors import all_sector_symbols, build_sectors_payload
from app.strategies import OptionChainSnapshot

IST = timezone(timedelta(hours=5, minutes=30))


def _empty_fyers_snapshot(index_key: str, error: str | None = None) -> OptionChainSnapshot:
    u_key = index_key.upper()
    spec = INDICES.get(u_key)
    return OptionChainSnapshot(
        index_key=u_key,
        exchange=spec.exchange if spec else "NSE",
        spot=0.0,
        change=0.0,
        change_pct=0.0,
        atm_strike=0,
        atm_straddle=0.0,
        dte=0,
        step=spec.step if spec else 50,
        lot_size=spec.lot_size if spec else 1,
        vix=0.0,
        pcr=0.0,
        selected_expiry="-",
        expiries=[],
        strikes={},
        source="fyers",
        timestamp=datetime.now(IST).strftime("%I:%M:%S %p"),
        market_open=False,
        error=error,
    )


class DataHub:
    """Maintains latest snapshots for all 6 indices with strict Fyers-only mode."""

    def __init__(self, config: RuntimeConfig) -> None:
        self.config = config
        self.fyers = FyersProvider(config)
        self.nse = NSEPublicProvider()
        self.sim = MarketSimulator()
        self._chains: dict[str, OptionChainSnapshot] = {}
        self._expiry_cache: dict[tuple[str, str], tuple[datetime, OptionChainSnapshot]] = {}
        self._sectors_cache: tuple[datetime, dict[str, Any]] | None = None
        self._last_watchlist_refresh: datetime | None = None
        self._last_error: str | None = None
        self._lock = asyncio.Lock()

        if self.config.data_source == "fyers":
            # Never seed fake simulator prices in Fyers-only mode
            for idx in INDEX_ORDER:
                cached = self.fyers._chain_cache.get((idx, ""))
                self._chains[idx] = cached[1] if cached else _empty_fyers_snapshot(idx)
            if self.fyers.is_configured:
                self.fyers.start_stream()
        else:
            for idx in INDEX_ORDER:
                self._chains[idx] = self.sim.get_chain(idx)

    def update_config(self, config: RuntimeConfig) -> None:
        self.config = config
        self.fyers.update_config(config)
        self._expiry_cache.clear()
        self._sectors_cache = None
        self._last_error = None
        self._last_watchlist_refresh = None
        if self.config.data_source == "fyers":
            for idx in INDEX_ORDER:
                cur = self._chains.get(idx)
                if cur and cur.source == "fyers":
                    cur.error = None
                elif cur and cur.source != "fyers":
                    cached = self.fyers._chain_cache.get((idx, ""))
                    self._chains[idx] = cached[1] if cached else _empty_fyers_snapshot(idx)

    async def refresh_active(
        self,
        active_index: str,
        expiry_token: str | None = None,
    ) -> OptionChainSnapshot:
        async with self._lock:
            source = self.config.data_source
            now = datetime.now(IST)
            refresh_all = (
                self._last_watchlist_refresh is None
                or (now - self._last_watchlist_refresh).total_seconds() >= 90.0
            )

            if source == "fyers":
                if not self.fyers.is_configured:
                    err = "Fyers API access token missing. Open Fyers Login to start live feed."
                    self._last_error = err
                    cur = self._chains.get(active_index)
                    if cur and cur.source == "fyers" and cur.strikes:
                        cur.error = err
                        self._chains[active_index] = cur
                        return cur
                    snap = _empty_fyers_snapshot(active_index, err)
                    self._chains[active_index] = snap
                    return snap

                try:
                    snap = await asyncio.to_thread(
                        self.fyers.fetch_chain, active_index, expiry_token, 24
                    )
                    self._chains[active_index] = snap
                    self._last_error = snap.error

                    if refresh_all:
                        for idx in INDEX_ORDER:
                            if idx == active_index:
                                continue
                            try:
                                s = await asyncio.to_thread(
                                    self.fyers.fetch_chain,
                                    idx,
                                    None,
                                    12,
                                    max_age_seconds=90.0,
                                    fetch_next_straddle=False,
                                    subscribe_options=False,
                                )
                                self._chains[idx] = s
                            except Exception:
                                existing = self._chains.get(idx)
                                if existing and existing.source == "fyers":
                                    self.fyers.apply_ws_ticks(existing)
                        self._last_watchlist_refresh = now
                    else:
                        # Still apply real-time Fyers WebSocket ticks to sidebar indices every cycle
                        for idx in INDEX_ORDER:
                            if idx != active_index and idx in self._chains and self._chains[idx].source == "fyers":
                                self.fyers.apply_ws_ticks(self._chains[idx])
                    return snap
                except Exception as exc:
                    self._last_error = f"Fyers live feed error: {exc}"
                    cur = self._chains.get(active_index)
                    if cur and cur.source == "fyers" and cur.strikes:
                        self.fyers.apply_ws_ticks(cur)
                        cur.error = self._last_error
                        return cur
                    snap = _empty_fyers_snapshot(active_index, self._last_error)
                    self.fyers.apply_ws_ticks(snap)
                    self._chains[active_index] = snap
                    return snap

            if source == "nse":
                try:
                    snap = await self.nse.fetch_chain(active_index, expiry_token)
                    self._chains[active_index] = snap
                    self._last_error = None
                    if refresh_all:
                        for idx in INDEX_ORDER:
                            if idx == active_index:
                                continue
                            if INDICES[idx].exchange == "NSE":
                                try:
                                    self._chains[idx] = await self.nse.fetch_chain(idx)
                                except Exception:
                                    self._chains[idx] = self.sim.get_chain(idx)
                            else:
                                self._chains[idx] = self.sim.get_chain(idx)
                        self._last_watchlist_refresh = now
                    return snap
                except Exception as exc:
                    self._last_error = f"NSE fallback to simulator: {exc}"
                    self.sim.tick()
                    snap = self.sim.get_chain(active_index, expiry_token)
                    snap.error = self._last_error
                    self._chains[active_index] = snap
                    return snap

            # Simulator mode (only when explicitly selected)
            self._last_error = None
            self.sim.tick()
            for idx in INDEX_ORDER:
                tok = expiry_token if idx == active_index else None
                self._chains[idx] = self.sim.get_chain(idx, tok)
            return self._chains[active_index]

    def get_snapshot(self, index_key: str) -> OptionChainSnapshot:
        return self._chains[index_key]

    def get_all_snapshots(self) -> dict[str, OptionChainSnapshot]:
        return self._chains

    def watchlist(self) -> list[dict[str, Any]]:
        return [self._chains[k].to_summary_dict() for k in INDEX_ORDER]

    @property
    def last_error(self) -> str | None:
        return self._last_error

    async def get_watchlist_quotes(
        self, symbols: list[str], *, subscribe_ws: bool = True
    ) -> dict[str, dict[str, float]]:
        if not symbols:
            return {}
        if self.config.data_source == "fyers":
            indian_syms = [s for s in symbols if s.startswith("NSE:") or s.startswith("BSE:")]
            global_syms = [s for s in symbols if not (s.startswith("NSE:") or s.startswith("BSE:"))]
            out: dict[str, dict[str, float]] = {}
            if global_syms:
                out.update(self.sim.get_quotes(global_syms, {}))
            if indian_syms and self.fyers.is_configured:
                try:
                    fyers_q = await asyncio.to_thread(
                        self.fyers.fetch_quotes, indian_syms, subscribe_ws=subscribe_ws
                    )
                    out.update(fyers_q)
                except Exception:
                    pass
            return out

        out = self.sim.get_quotes(symbols, self._chains)
        return out

    async def get_expiry_chain(
        self, index_key: str, expiry_token: str | None
    ) -> OptionChainSnapshot:
        base = self._chains.get(index_key)
        if base is not None and not expiry_token:
            return base
        if base is not None:
            for exp in base.expiries:
                if exp.label == base.selected_expiry and exp.token == expiry_token:
                    return base

        now = datetime.now(IST)
        cache_key = (index_key.upper(), str(expiry_token or ""))
        cached = self._expiry_cache.get(cache_key)
        if cached and (now - cached[0]).total_seconds() < 15.0:
            snap = cached[1]
            if self.config.data_source == "fyers":
                self.fyers.apply_ws_ticks(snap)
            return snap

        if self.config.data_source == "fyers":
            if self.fyers.is_configured:
                try:
                    snap = await asyncio.to_thread(
                        self.fyers.fetch_chain,
                        index_key,
                        expiry_token,
                        24,
                        max_age_seconds=30.0,
                        fetch_next_straddle=False,
                    )
                    self._expiry_cache[cache_key] = (now, snap)
                    return snap
                except Exception as exc:
                    return _empty_fyers_snapshot(index_key, f"Fyers live feed error: {exc}")
            return _empty_fyers_snapshot(index_key, "Fyers credentials not configured.")

        snap: OptionChainSnapshot | None = None
        if self.config.data_source == "nse" and index_key.upper() in INDICES:
            try:
                snap = await self.nse.fetch_chain(index_key, expiry_token)
            except Exception:
                snap = None

        if snap is None:
            snap = self.sim.get_chain(index_key, expiry_token, strike_radius=40)

        self._expiry_cache[cache_key] = (now, snap)
        return snap

    async def get_full_option_chain(
        self, symbol: str, expiry_token: str | None = None
    ) -> OptionChainSnapshot:
        sym_u = symbol.strip().upper()
        if self.config.data_source == "fyers":
            if not self.fyers.is_configured:
                return _empty_fyers_snapshot(sym_u, "Fyers credentials not configured.")
            try:
                return await asyncio.to_thread(
                    self.fyers.fetch_chain,
                    sym_u,
                    expiry_token,
                    40,
                    max_age_seconds=20.0,
                    fetch_next_straddle=False,
                )
            except Exception as exc:
                return _empty_fyers_snapshot(sym_u, f"Fyers live feed error: {exc}")

        snap: OptionChainSnapshot | None = None
        if self.config.data_source == "nse" and sym_u in INDICES:
            try:
                snap = await self.nse.fetch_chain(sym_u, expiry_token)
            except Exception:
                snap = None

        if snap is None:
            snap = self.sim.get_chain(sym_u, expiry_token, strike_radius=40)
        return snap

    async def get_sectors_data(self, force: bool = False) -> dict[str, Any]:
        now = datetime.now(IST)
        if (
            not force
            and self.config.data_source == "fyers"
            and self._sectors_cache is not None
            and (now - self._sectors_cache[0]).total_seconds() < 15.0
        ):
            return self._sectors_cache[1]
        symbols = all_sector_symbols()
        quotes = await self.get_watchlist_quotes(symbols)
        payload = build_sectors_payload(quotes)
        self._sectors_cache = (now, payload)
        return payload
