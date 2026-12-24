"""Fyers API v3 OAuth2, real-time FyersDataSocket WebSocket, and rate-safe Option Chain provider."""

from __future__ import annotations

import base64
import copy
import csv
import gc
import hashlib
import json
import logging
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx
from fyers_apiv3 import fyersModel
from fyers_apiv3.FyersWebsocket import data_ws
from requests.adapters import HTTPAdapter


class _IPv4HTTPAdapter(HTTPAdapter):
    """Force outbound sockets onto IPv4 so ISPs with dynamic IPv6 don't trip Fyers IP whitelists."""

    def init_poolmanager(self, *args, **kwargs):
        kwargs.setdefault("source_address", ("0.0.0.0", 0))
        return super().init_poolmanager(*args, **kwargs)

from app.config import BASE_DIR, INDEX_ORDER, INDICES, RuntimeConfig
from app.strategies import ExpiryInfo, OptionChainSnapshot, StrikeData

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))
CACHE_DIR = BASE_DIR / "cache"
MASTER_CACHE_PATH = CACHE_DIR / "fyers_fo_master.json"
LAST_CHAINS_PATH = CACHE_DIR / "fyers_last_chains.json"
INDIA_VIX_SYM = "NSE:INDIAVIX-INDEX"
CORE_INDEX_SYMS = {INDICES[k].fyers_symbol for k in INDEX_ORDER} | {INDIA_VIX_SYM}
MAX_WS_SYMBOLS = 180
REST_MIN_INTERVAL_SECS = 0.52


def _jwt_exp_epoch(token: str) -> float | None:
    """Extract `exp` epoch seconds from a Fyers JWT without verifying signature."""
    raw = (token or "").strip()
    parts = raw.split(".")
    if len(parts) != 3 or not parts[1]:
        return None
    try:
        pad = "=" * (-len(parts[1]) % 4)
        payload = json.loads(base64.urlsafe_b64decode(parts[1] + pad).decode("utf-8"))
        exp = payload.get("exp")
        return float(exp) if exp is not None else None
    except Exception:
        return None


def _is_market_hours(now_ist: datetime | None = None) -> bool:
    now = now_ist or datetime.now(IST)
    if now.weekday() >= 5:
        return False
    hhmm = now.hour * 100 + now.minute
    return 900 <= hhmm <= 1540


def _snapshot_to_cache_dict(snap: OptionChainSnapshot) -> dict[str, Any]:
    return {
        "index_key": snap.index_key,
        "exchange": snap.exchange,
        "spot": snap.spot,
        "change": snap.change,
        "change_pct": snap.change_pct,
        "atm_strike": snap.atm_strike,
        "atm_straddle": snap.atm_straddle,
        "dte": snap.dte,
        "step": snap.step,
        "lot_size": snap.lot_size,
        "vix": snap.vix,
        "pcr": snap.pcr,
        "selected_expiry": snap.selected_expiry,
        "current_straddle": snap.current_straddle,
        "current_straddle_chg": snap.current_straddle_chg,
        "current_straddle_chg_pct": snap.current_straddle_chg_pct,
        "next_straddle": snap.next_straddle,
        "next_straddle_chg": snap.next_straddle_chg,
        "next_straddle_chg_pct": snap.next_straddle_chg_pct,
        "straddle_diff": snap.straddle_diff,
        "straddle_diff_chg": snap.straddle_diff_chg,
        "straddle_diff_chg_pct": snap.straddle_diff_chg_pct,
        "vix_chg": snap.vix_chg,
        "vix_chg_pct": snap.vix_chg_pct,
        "pcr_chg": snap.pcr_chg,
        "expiries": [e.to_dict() for e in snap.expiries],
        "strikes": [s.to_dict() for s in snap.sorted_strikes()],
        "source": snap.source,
        "timestamp": snap.timestamp,
        "market_open": snap.market_open,
    }


def _snapshot_from_cache_dict(d: dict[str, Any]) -> OptionChainSnapshot:
    strikes: dict[int, StrikeData] = {}
    for row in d.get("strikes", []):
        k = int(row["strike"])
        strikes[k] = StrikeData(
            strike=k,
            call_ltp=float(row.get("call_ltp", 0.0)),
            put_ltp=float(row.get("put_ltp", 0.0)),
            call_chg=float(row.get("call_chg", 0.0)),
            put_chg=float(row.get("put_chg", 0.0)),
            call_bid=float(row.get("call_bid", 0.0)),
            call_ask=float(row.get("call_ask", 0.0)),
            put_bid=float(row.get("put_bid", 0.0)),
            put_ask=float(row.get("put_ask", 0.0)),
            call_delta=float(row.get("call_delta", 0.0)),
            put_delta=float(row.get("put_delta", 0.0)),
            call_oi=int(row.get("call_oi", 0)),
            put_oi=int(row.get("put_oi", 0)),
            call_oich=int(row.get("call_oich", 0)),
            put_oich=int(row.get("put_oich", 0)),
            call_iv=float(row.get("call_iv", 0.0)),
            put_iv=float(row.get("put_iv", 0.0)),
            call_volume=int(row.get("call_volume", 0)),
            put_volume=int(row.get("put_volume", 0)),
            call_symbol=str(row.get("call_symbol", "")),
            put_symbol=str(row.get("put_symbol", "")),
        )
    expiries = [
        ExpiryInfo(
            label=str(e.get("label", "")),
            dte=int(e.get("dte", 0)),
            token=str(e.get("token", "")),
            flag=str(e.get("flag", "W")),
        )
        for e in d.get("expiries", [])
    ]
    return OptionChainSnapshot(
        index_key=str(d["index_key"]),
        exchange=str(d["exchange"]),
        spot=float(d.get("spot", 0.0)),
        change=float(d.get("change", 0.0)),
        change_pct=float(d.get("change_pct", 0.0)),
        atm_strike=int(d.get("atm_strike", 0)),
        atm_straddle=float(d.get("atm_straddle", 0.0)),
        dte=int(d.get("dte", 0)),
        step=int(d.get("step", 50)),
        lot_size=int(d.get("lot_size") or (INDICES[str(d["index_key"]).upper()].lot_size if str(d.get("index_key", "")).upper() in INDICES else 65)),
        vix=float(d.get("vix", 0.0)),
        pcr=float(d.get("pcr", 1.0)),
        selected_expiry=str(d.get("selected_expiry", "")),
        current_straddle=float(d.get("current_straddle", 0.0)),
        current_straddle_chg=float(d.get("current_straddle_chg", 0.0)),
        current_straddle_chg_pct=float(d.get("current_straddle_chg_pct", 0.0)),
        next_straddle=float(d.get("next_straddle", 0.0)),
        next_straddle_chg=float(d.get("next_straddle_chg", 0.0)),
        next_straddle_chg_pct=float(d.get("next_straddle_chg_pct", 0.0)),
        straddle_diff=float(d.get("straddle_diff", 0.0)),
        straddle_diff_chg=float(d.get("straddle_diff_chg", 0.0)),
        straddle_diff_chg_pct=float(d.get("straddle_diff_chg_pct", 0.0)),
        vix_chg=float(d.get("vix_chg", 0.0)),
        vix_chg_pct=float(d.get("vix_chg_pct", 0.0)),
        pcr_chg=float(d.get("pcr_chg", 0.0)),
        expiries=expiries,
        strikes=strikes,
        source="fyers",
        timestamp=str(d.get("timestamp", "")),
        market_open=bool(d.get("market_open", False)),
    )


class FyersProvider:
    """Wraps Fyers API v3 OAuth2, real-time FyersDataSocket WebSocket, and cached REST endpoints."""

    def __init__(self, config: RuntimeConfig) -> None:
        self.config = config
        self._client: fyersModel.FyersModel | None = None
        self._order_client: fyersModel.FyersModel | None = None
        self._last_error: str | None = None
        self._lock = threading.Lock()

        # Real-time WebSocket stream state
        self._ws_client: data_ws.FyersDataSocket | None = None
        self._ws_thread: threading.Thread | None = None
        self._ws_connected: bool = False
        self._ws_ticks: dict[str, dict[str, Any]] = {}
        self._ws_subscribed: set[str] = set()
        self._ws_pending: set[str] = set()
        self._pinned_ws_syms: set[str] = set()
        self._ws_last_msg: datetime | None = None
        self._active_ws_index: str = ""

        # Smart caches & rate-limit protection
        self._chain_cache: dict[tuple[str, str], tuple[datetime, OptionChainSnapshot]] = {}
        self._quote_cache: dict[str, tuple[datetime, dict[str, float]]] = {}
        self._rest_blocked_until: datetime | None = None
        self._rest_call_lock = threading.Lock()
        self._refresh_lock = threading.Lock()
        self._refresh_backoff_until: datetime | None = None
        self._last_rest_ts: float = 0.0
        self._last_disk_save: datetime | None = None
        self._funds_cache: tuple[datetime, float] | None = None
        self._margin_cache: dict[str, tuple[datetime, dict[str, float]]] = {}

        # Daily symbol master (zero REST quota)
        self._master_by_under: dict[str, dict[str, Any]] = {}
        self._master_futures: dict[str, str] = {}
        self._master_loading: bool = False

        self._rebuild_client()
        self._load_disk_cache()

    def _throttle_rest(self) -> None:
        """Space out Fyers REST calls so we stay safely below the 5 req/sec Standard plan limit."""
        with self._rest_call_lock:
            now_mono = time.monotonic()
            wait = REST_MIN_INTERVAL_SECS - (now_mono - self._last_rest_ts)
            if wait > 0:
                time.sleep(wait)
            self._last_rest_ts = time.monotonic()

    def _apply_rest_cooldown(self, code: Any, msg: str | None, now_ist: datetime) -> None:
        text = str(msg or "").lower()
        if "valid token" in text or ("token" in text and ("expire" in text or "invalid" in text)):
            self._rest_blocked_until = now_ist + timedelta(seconds=30)
        elif "requests/day" in text or "daily" in text or "per day" in text:
            self._rest_blocked_until = now_ist + timedelta(minutes=10)
        elif "minute" in text:
            self._rest_blocked_until = now_ist + timedelta(seconds=12)
        elif code == -360 or "second" in text or "limit" in text:
            self._rest_blocked_until = now_ist + timedelta(seconds=3)

    def _rebuild_client(self) -> None:
        if self.config.fyers_app_id and self.config.fyers_access_token:
            self._client = fyersModel.FyersModel(
                client_id=self.config.fyers_app_id,
                token=self.config.fyers_access_token,
                is_async=False,
                log_path="",
            )
            try:
                if hasattr(self._client, "service") and hasattr(self._client.service, "session"):
                    ipv4_adapter = _IPv4HTTPAdapter()
                    self._client.service.session.mount("https://", ipv4_adapter)
                    self._client.service.session.mount("http://", ipv4_adapter)
            except Exception:
                pass
            proxy_url = (self.config.fyers_order_proxy_url or "").strip()
            if proxy_url:
                oc = fyersModel.FyersModel(
                    client_id=self.config.fyers_app_id,
                    token=self.config.fyers_access_token,
                    is_async=False,
                    log_path="",
                )
                try:
                    if hasattr(oc, "service") and hasattr(oc.service, "session"):
                        oc.service.session.proxies.update({"http": proxy_url, "https": proxy_url})
                except Exception:
                    pass
                self._order_client = oc
            else:
                self._order_client = None
        else:
            self._client = None
            self._order_client = None

    def get_outbound_ip(self) -> str | None:
        """Detect public IPv4 address used when sending Fyers orders (honoring order_proxy_url)."""
        if os.getenv("STRATDESK_DISABLE_FYERS_NETWORK") == "1":
            return None
        proxy_url = (self.config.fyers_order_proxy_url or "").strip()
        try:
            kwargs: dict[str, Any] = {"timeout": 5.0}
            if proxy_url:
                kwargs["proxy"] = proxy_url
            res = httpx.get("https://api.ipify.org", **kwargs)
            if res.status_code == 200:
                return res.text.strip()
        except Exception:
            pass
        return None

    def update_config(self, config: RuntimeConfig) -> None:
        token_changed = config.fyers_access_token != self.config.fyers_access_token
        self.config = config
        self._last_error = None
        self._rest_blocked_until = None
        self._rebuild_client()
        if token_changed:
            self.stop_stream()
        if self.is_configured and self.config.data_source == "fyers":
            self.start_stream()

    @property
    def is_configured(self) -> bool:
        return bool(self.config.fyers_app_id and self.config.fyers_access_token)

    def token_expiry_error(self) -> str | None:
        tok = (self.config.fyers_access_token or "").strip()
        if not tok:
            return None
        exp = _jwt_exp_epoch(tok)
        if exp is None or time.time() < exp:
            return None
        exp_str = datetime.fromtimestamp(exp, IST).strftime("%d %b %I:%M %p IST")
        return f"Fyers daily access token expired ({exp_str}). Click Reconnect Fyers to sign in for today."

    @property
    def ws_connected(self) -> bool:
        return self._ws_connected

    @property
    def ws_tick_count(self) -> int:
        return len(self._ws_ticks)

    @property
    def rest_cooldown_seconds(self) -> int:
        if not self._rest_blocked_until:
            return 0
        rem = (self._rest_blocked_until - datetime.now(IST)).total_seconds()
        return max(0, int(rem))

    # ------------------------------------------------------------------
    # Disk Persistence (Last real Fyers chains + Daily Symbol Master)
    # ------------------------------------------------------------------
    def _load_disk_cache(self) -> None:
        now = datetime.now(IST)
        if LAST_CHAINS_PATH.exists():
            try:
                raw = json.loads(LAST_CHAINS_PATH.read_text(encoding="utf-8"))
                saved_date = raw.get("date")
                if saved_date == now.date().isoformat():
                    for key_str, entry in raw.get("chains", {}).items():
                        idx_k, exp_tok = key_str.split("|", 1)
                        snap = _snapshot_from_cache_dict(entry)
                        # Mark loaded cache stale by 25s so first REST refresh runs if quota allows
                        self._chain_cache[(idx_k, exp_tok)] = (now - timedelta(seconds=25), snap)
            except Exception:
                pass
        if MASTER_CACHE_PATH.exists():
            try:
                raw_m = json.loads(MASTER_CACHE_PATH.read_text(encoding="utf-8"))
                if raw_m.get("date") == now.date().isoformat() and "futures" in raw_m:
                    self._master_by_under = raw_m.get("underlyings", {})
                    self._master_futures = raw_m.get("futures", {})
                    if self._master_futures:
                        from app.watchlist import update_futures_map

                        update_futures_map(self._master_futures)
            except Exception:
                pass

    def _save_disk_cache(self) -> None:
        now = datetime.now(IST)
        if self._last_disk_save and (now - self._last_disk_save).total_seconds() < 15.0:
            return
        self._last_disk_save = now
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            out: dict[str, Any] = {}
            with self._lock:
                for (idx_k, exp_tok), (_, snap) in self._chain_cache.items():
                    if snap.spot > 0 and snap.strikes:
                        out[f"{idx_k}|{exp_tok}"] = _snapshot_to_cache_dict(snap)
            if out:
                LAST_CHAINS_PATH.write_text(
                    json.dumps({"date": now.date().isoformat(), "chains": out}),
                    encoding="utf-8",
                )
        except Exception:
            pass

    def _ensure_symbol_master_async(self) -> None:
        if self._master_by_under or self._master_loading:
            return
        if os.getenv("STRATDESK_DISABLE_FYERS_NETWORK") == "1":
            return
        self._master_loading = True

        def _worker() -> None:
            try:
                from app.watchlist import POPULAR_STOCKS, update_futures_map

                wanted_nse = set(INDEX_ORDER) | {st["label"].upper() for st in POPULAR_STOCKS} | {"LT", "M&M"}
                wanted_bse = {"SENSEX", "BANKEX"}
                parsed: dict[str, dict[str, Any]] = {}
                fut_candidates: dict[str, list[tuple[str, str]]] = {}

                for url, target_set in (
                    ("https://public.fyers.in/sym_details/NSE_FO.csv", wanted_nse),
                    ("https://public.fyers.in/sym_details/BSE_FO.csv", wanted_bse),
                ):
                    try:
                        with httpx.stream("GET", url, timeout=25.0) as res:
                            if res.status_code != 200:
                                continue
                            for row in csv.reader(res.iter_lines()):
                                if len(row) < 17:
                                    continue
                                under = str(row[13] or "").strip().upper()
                                if under not in target_set:
                                    continue
                                opt_type = str(row[16] or "").strip().upper()
                                exp_tok = str(row[8] or "").strip()
                                sym_t = str(row[9] or "").strip()
                                if not exp_tok or not sym_t:
                                    continue

                                # Parse Futures (optType == "XX" / "" or ticker ends with FUT)
                                if opt_type not in ("CE", "PE"):
                                    if sym_t.endswith("FUT"):
                                        fut_candidates.setdefault(under, []).append((exp_tok, sym_t))
                                    continue

                                try:
                                    exp_disp = datetime.fromtimestamp(int(exp_tok), IST).strftime("%d %b %Y")
                                    strike_i = int(round(float(row[15] or 0.0)))
                                    lot = int(float(row[3] or 1))
                                except Exception:
                                    continue
                                if strike_i <= 0:
                                    continue
                                exp_flag = "M" if re.search(r"\d{2}[A-Z]{3}\d+", sym_t) else "W"
                                u_bucket = parsed.setdefault(under, {"lot": lot, "expiries": {}, "strikes": {}})
                                u_bucket["lot"] = lot
                                if exp_tok not in u_bucket["expiries"]:
                                    u_bucket["expiries"][exp_tok] = {
                                        "token": exp_tok,
                                        "disp": exp_disp,
                                        "flag": exp_flag,
                                    }
                                exp_map = u_bucket["strikes"].setdefault(exp_tok, {})
                                k_entry = exp_map.setdefault(str(strike_i), {})
                                k_entry[opt_type] = sym_t
                    except Exception as exc:
                        logger.debug("Fyers symbol master fetch skip (%s): %s", url, exc)
                    finally:
                        gc.collect()

                resolved_futs: dict[str, str] = {}
                for under, cands in fut_candidates.items():
                    cands.sort(key=lambda x: str(x[0]))
                    resolved_futs[under] = cands[0][1]

                if resolved_futs:
                    self._master_futures = resolved_futs
                    update_futures_map(resolved_futs)

                if parsed or resolved_futs:
                    self._master_by_under = parsed
                    CACHE_DIR.mkdir(parents=True, exist_ok=True)
                    MASTER_CACHE_PATH.write_text(
                        json.dumps(
                            {
                                "date": datetime.now(IST).date().isoformat(),
                                "underlyings": parsed,
                                "futures": resolved_futs,
                            }
                        ),
                        encoding="utf-8",
                    )
            finally:
                self._master_loading = False

        threading.Thread(target=_worker, daemon=True, name="fyers-master-loader").start()

    # ------------------------------------------------------------------
    # Real-Time FyersDataSocket WebSocket Stream (0 REST Quota)
    # ------------------------------------------------------------------
    def start_stream(self) -> None:
        if os.getenv("STRATDESK_DISABLE_FYERS_NETWORK") == "1":
            return
        if not self.is_configured:
            return
        expiry_msg = self.token_expiry_error()
        if expiry_msg:
            if self.refresh_access_token():
                expiry_msg = self.token_expiry_error()
            if expiry_msg:
                self._last_error = expiry_msg
                return
        self._ensure_symbol_master_async()
        with self._lock:
            if self._ws_client is not None:
                return
            base_syms = [INDICES[k].fyers_symbol for k in INDEX_ORDER] + [INDIA_VIX_SYM]
            self._ws_pending.update(base_syms)
            token_full = f"{self.config.fyers_app_id}:{self.config.fyers_access_token}"

            def _on_connect() -> None:
                self._ws_connected = True
                with self._lock:
                    to_sub = sorted((self._ws_pending | self._ws_subscribed))[:MAX_WS_SYMBOLS]
                    self._ws_pending.clear()
                    if to_sub and self._ws_client is not None:
                        try:
                            self._ws_client.subscribe(
                                symbols=to_sub,
                                data_type="SymbolUpdate",
                            )
                            self._ws_subscribed.update(to_sub)
                        except Exception as exc:
                            logger.debug("FyersDataSocket subscribe on connect error: %s", exc)

            def _on_close(_msg: Any = None) -> None:
                self._ws_connected = False

            def _on_error(err: Any) -> None:
                if isinstance(err, dict) and err.get("code") in (-300, 51001):
                    logger.debug("Fyers WebSocket subscription notice: %s", err)
                    return
                self._last_error = f"Fyers WebSocket: {err}"

            def _on_message(msg: Any) -> None:
                self._handle_ws_message(msg)

            client = data_ws.FyersDataSocket(
                access_token=token_full,
                log_path="",
                litemode=False,
                write_to_file=False,
                reconnect=True,
                on_connect=_on_connect,
                on_close=_on_close,
                on_error=_on_error,
                on_message=_on_message,
            )
            self._ws_client = client
            t = threading.Thread(target=client.connect, daemon=True, name="fyers-data-ws")
            self._ws_thread = t
            t.start()

    def stop_stream(self) -> None:
        with self._lock:
            client = self._ws_client
            self._ws_client = None
            self._ws_connected = False
            self._ws_subscribed.clear()
            self._ws_pending.clear()
        if client is not None:
            try:
                client.close_connection()
            except Exception:
                pass

    def _handle_ws_message(self, msg: Any) -> None:
        items = msg if isinstance(msg, list) else [msg] if isinstance(msg, dict) else []
        now = datetime.now(IST)
        for item in items:
            if not isinstance(item, dict):
                continue
            sym = str(item.get("symbol") or item.get("n") or "").strip()
            if not sym:
                continue
            raw_ltp = item.get("ltp") if item.get("ltp") is not None else item.get("lp")
            if raw_ltp is None:
                continue
            ltp = float(raw_ltp)
            prev = float(item.get("prev_close_price") or 0.0)
            chg = float(item.get("ch")) if item.get("ch") is not None else (round(ltp - prev, 2) if prev > 0 else 0.0)
            chg_pct = (
                float(item.get("chp"))
                if item.get("chp") is not None
                else (round((chg / prev) * 100.0, 2) if prev > 0 else 0.0)
            )
            with self._lock:
                old = self._ws_ticks.get(sym, {})
                self._ws_ticks[sym] = {
                    "ltp": round(ltp, 2),
                    "change": round(chg, 2),
                    "change_pct": round(chg_pct, 2),
                    "low": float(item.get("low_price") or old.get("low") or ltp),
                    "high": float(item.get("high_price") or old.get("high") or ltp),
                    "bid": float(item.get("bid_price") or old.get("bid") or ltp),
                    "ask": float(item.get("ask_price") or old.get("ask") or ltp),
                    "volume": int(item.get("vol_traded_today") or old.get("volume") or 0),
                    "oi": int(item.get("OI") or item.get("oi") or old.get("oi") or 0),
                    "ts": now,
                }
                self._ws_last_msg = now
                if self._last_error and self._last_error.startswith("Fyers WebSocket:"):
                    self._last_error = None

    def subscribe_symbols(
        self,
        symbols: list[str],
        *,
        replace_options: bool = False,
        owner_index: str = "",
        pin: bool = False,
    ) -> None:
        indian = [
            s
            for s in dict.fromkeys(symbols)
            if isinstance(s, str) and (s.startswith("NSE:") or s.startswith("BSE:")) and " " not in s
        ]
        if not indian:
            return
        with self._lock:
            if pin:
                self._pinned_ws_syms.update(indian)
            idx_changed = bool(owner_index and self._active_ws_index and owner_index != self._active_ws_index)
            if owner_index:
                self._active_ws_index = owner_index

            new_syms = [s for s in indian if s not in self._ws_subscribed and s not in self._ws_pending]
            if (replace_options and idx_changed) or (
                replace_options and len(self._ws_subscribed) + len(new_syms) > MAX_WS_SYMBOLS
            ):
                if self._ws_connected and self._ws_client is not None:
                    keep_set = CORE_INDEX_SYMS | self._pinned_ws_syms | set(indian)
                    to_unsub = sorted(s for s in self._ws_subscribed if s not in keep_set)
                    if to_unsub:
                        try:
                            self._ws_client.unsubscribe(symbols=to_unsub, data_type="SymbolUpdate")
                        except Exception:
                            pass
                        self._ws_subscribed.difference_update(to_unsub)
                new_syms = [s for s in indian if s not in self._ws_subscribed and s not in self._ws_pending]

            if not new_syms:
                return
            room = max(0, MAX_WS_SYMBOLS - len(self._ws_subscribed) - len(self._ws_pending))
            if room <= 0:
                return
            batch = new_syms[:room]
            if self._ws_connected and self._ws_client is not None:
                try:
                    self._ws_client.subscribe(symbols=batch, data_type="SymbolUpdate")
                    self._ws_subscribed.update(batch)
                except Exception:
                    self._ws_pending.update(batch)
            else:
                self._ws_pending.update(batch)

    def apply_ws_ticks(self, snap: OptionChainSnapshot) -> OptionChainSnapshot:
        """Overlay live FyersDataSocket ticks onto a Fyers OptionChainSnapshot."""
        u_key = snap.index_key.upper()
        spot_sym = INDICES[u_key].fyers_symbol if u_key in INDICES else (
            u_key if ":" in u_key else f"NSE:{u_key}-EQ"
        )
        with self._lock:
            ticks = dict(self._ws_ticks)

        if spot_sym in ticks and ticks[spot_sym]["ltp"] > 0:
            t = ticks[spot_sym]
            snap.spot = round(t["ltp"], 2)
            if t["change"] != 0 or t["change_pct"] != 0:
                snap.change = round(t["change"], 2)
                snap.change_pct = round(t["change_pct"], 2)

        if INDIA_VIX_SYM in ticks and ticks[INDIA_VIX_SYM]["ltp"] > 0:
            tv = ticks[INDIA_VIX_SYM]
            snap.vix = round(tv["ltp"], 2)
            if tv["change"] != 0 or tv["change_pct"] != 0:
                snap.vix_chg = round(tv["change"], 2)
                snap.vix_chg_pct = round(tv["change_pct"], 2)

        updated_strikes = False
        for row in snap.strikes.values():
            if row.call_symbol and row.call_symbol in ticks:
                tc = ticks[row.call_symbol]
                if tc["ltp"] > 0:
                    row.call_ltp = tc["ltp"]
                    row.call_chg = tc["change"]
                    row.call_bid = tc["bid"]
                    row.call_ask = tc["ask"]
                    if tc["volume"] > 0:
                        row.call_volume = tc["volume"]
                    if tc["oi"] > 0:
                        row.call_oi = tc["oi"]
                    updated_strikes = True
            if row.put_symbol and row.put_symbol in ticks:
                tp = ticks[row.put_symbol]
                if tp["ltp"] > 0:
                    row.put_ltp = tp["ltp"]
                    row.put_chg = tp["change"]
                    row.put_bid = tp["bid"]
                    row.put_ask = tp["ask"]
                    if tp["volume"] > 0:
                        row.put_volume = tp["volume"]
                    if tp["oi"] > 0:
                        row.put_oi = tp["oi"]
                    updated_strikes = True

        if snap.strikes and snap.spot > 0:
            snap.atm_strike = min(snap.strikes.keys(), key=lambda x: abs(x - snap.spot))
            atm_row = snap.strikes.get(snap.atm_strike)
            if atm_row:
                snap.atm_straddle = round(atm_row.straddle, 2)
                if snap.expiries and snap.selected_expiry == snap.expiries[0].label:
                    snap.current_straddle = snap.atm_straddle
                    if snap.next_straddle > 0:
                        snap.straddle_diff = round(snap.next_straddle - snap.current_straddle, 2)
                elif len(snap.expiries) > 1 and snap.selected_expiry == snap.expiries[1].label:
                    snap.next_straddle = snap.atm_straddle
                    if snap.current_straddle > 0:
                        snap.straddle_diff = round(snap.next_straddle - snap.current_straddle, 2)
        if updated_strikes or (spot_sym in ticks):
            snap.timestamp = datetime.now(IST).strftime("%I:%M:%S %p")
        return snap

    # ------------------------------------------------------------------
    # OAuth2 & Profile
    # ------------------------------------------------------------------
    def generate_auth_url(self) -> str:
        if not self.config.fyers_app_id or not self.config.fyers_secret_id:
            raise ValueError("Both FYERS_APP_ID and FYERS_SECRET_ID are required for OAuth login.")
        session = fyersModel.SessionModel(
            client_id=self.config.fyers_app_id,
            secret_key=self.config.fyers_secret_id,
            redirect_uri=self.config.fyers_redirect_uri,
            response_type="code",
            grant_type="authorization_code",
        )
        return session.generate_authcode()

    def exchange_auth_code(self, auth_code: str) -> str:
        if not self.config.fyers_app_id or not self.config.fyers_secret_id:
            raise ValueError("FYERS_APP_ID and FYERS_SECRET_ID must be configured.")
        session = fyersModel.SessionModel(
            client_id=self.config.fyers_app_id,
            secret_key=self.config.fyers_secret_id,
            redirect_uri=self.config.fyers_redirect_uri,
            response_type="code",
            grant_type="authorization_code",
        )
        session.set_token(auth_code)
        response = session.generate_token()
        if response.get("s") != "ok" or not response.get("access_token"):
            msg = response.get("message") or str(response)
            raise RuntimeError(f"Fyers token exchange failed: {msg}")
        token = response["access_token"]
        refresh_tok = str(response.get("refresh_token") or "").strip()
        self.config.fyers_access_token = token
        if refresh_tok:
            self.config.fyers_refresh_token = refresh_tok
        self.config.data_source = "fyers"
        self.config.save()
        self._rest_blocked_until = None
        self._refresh_backoff_until = None
        self._rebuild_client()
        self._last_error = None
        self.stop_stream()
        self.start_stream()
        return token

    @property
    def can_auto_refresh(self) -> bool:
        return bool(
            self.config.fyers_app_id
            and self.config.fyers_secret_id
            and self.config.fyers_refresh_token
            and self.config.fyers_pin
        )

    def refresh_access_token(self, *, force: bool = False) -> str | None:
        """Renew daily Fyers access_token automatically using 15-day refresh_token + PIN."""
        if os.getenv("STRATDESK_DISABLE_FYERS_NETWORK") == "1":
            return None
        if not self.can_auto_refresh:
            return None
        with self._refresh_lock:
            now = datetime.now(IST)
            if not force and not self.token_expiry_error():
                return self.config.fyers_access_token
            if not force and self._refresh_backoff_until and now < self._refresh_backoff_until:
                return None
            app_hash = hashlib.sha256(
                f"{self.config.fyers_app_id}:{self.config.fyers_secret_id}".encode("utf-8")
            ).hexdigest()
            try:
                res = httpx.post(
                    "https://api-t1.fyers.in/api/v3/validate-refresh-token",
                    json={
                        "grant_type": "refresh_token",
                        "appIdHash": app_hash,
                        "refresh_token": self.config.fyers_refresh_token.strip(),
                        "pin": self.config.fyers_pin.strip(),
                    },
                    timeout=12.0,
                )
                body = res.json() if res.status_code == 200 else {}
                new_tok = str(body.get("access_token") or "").strip()
                if res.status_code == 200 and body.get("s") == "ok" and new_tok:
                    self.config.fyers_access_token = new_tok
                    new_ref = str(body.get("refresh_token") or "").strip()
                    if new_ref:
                        self.config.fyers_refresh_token = new_ref
                    self.config.data_source = "fyers"
                    self.config.save()
                    self._rest_blocked_until = None
                    self._refresh_backoff_until = None
                    self._last_error = None
                    self._rebuild_client()
                    self.stop_stream()
                    self.start_stream()
                    logger.info("Fyers daily access token auto-renewed via refresh_token.")
                    return new_tok
                self._refresh_backoff_until = now + timedelta(minutes=5)
                msg = (body.get("message") if isinstance(body, dict) else None) or f"HTTP {res.status_code}"
                logger.warning("Fyers refresh_access_token failed: %s", msg)
            except Exception as exc:
                self._refresh_backoff_until = now + timedelta(minutes=2)
                logger.warning("Fyers refresh_access_token error: %s", exc)
            return None

    def test_profile(self) -> dict[str, Any]:
        if not self._client:
            raise RuntimeError("Fyers client not initialized (missing App ID or Access Token).")
        res = self._client.get_profile()
        if res.get("s") != "ok":
            raise RuntimeError(res.get("message") or str(res))
        return res.get("data", {})

    def fetch_available_margin(self) -> float | None:
        """Fetch Available Balance from Fyers Funds API (cached briefly for UI speed)."""
        if os.getenv("STRATDESK_DISABLE_FYERS_NETWORK") == "1" or not self._client or self.token_expiry_error():
            return None
        now = datetime.now(IST)
        if self._funds_cache and (now - self._funds_cache[0]).total_seconds() < 10.0:
            return self._funds_cache[1]
        try:
            self._throttle_rest()
            res = self._client.funds()
            if isinstance(res, dict) and res.get("s") == "ok":
                for row in res.get("fund_limit", []):
                    title = str(row.get("title") or "").lower()
                    if "available" in title or row.get("id") == 10:
                        amt = round(float(row.get("equityAmount") or 0.0), 2)
                        self._funds_cache = (now, amt)
                        return amt
                # Fallback to id 1 (Total Balance) if Available row absent
                for row in res.get("fund_limit", []):
                    if row.get("id") == 1:
                        amt = round(float(row.get("equityAmount") or 0.0), 2)
                        self._funds_cache = (now, amt)
                        return amt
        except Exception:
            pass
        return None

    def fetch_basket_margin(
        self,
        legs: list[dict[str, Any]],
        *,
        product_type: str = "MARGIN",
    ) -> dict[str, float] | None:
        """Query Fyers multi-order margin calculator for real Exchange SPAN + Exposure margin."""
        if os.getenv("STRATDESK_DISABLE_FYERS_NETWORK") == "1" or not self.is_configured or self.token_expiry_error():
            return None
        if not legs:
            return None
        p_type = "INTRADAY" if str(product_type).upper() == "INTRADAY" else "MARGIN"
        sorted_legs = sorted(legs, key=lambda l: 0 if l.get("action") == "BUY" else 1)
        payload_rows: list[dict[str, Any]] = []
        sig_parts: list[str] = [p_type]
        for l in sorted_legs:
            sym = str(l.get("symbol") or "").strip()
            qty = int(l.get("total_qty") or 0)
            if not sym or ":" not in sym or qty <= 0:
                return None
            side_int = 1 if l.get("action") == "BUY" else -1
            payload_rows.append(
                {
                    "symbol": sym,
                    "qty": qty,
                    "side": side_int,
                    "type": 2,
                    "productType": p_type,
                    "limitPrice": 0,
                    "stopFlag": False,
                    "stopPrice": 0,
                }
            )
            sig_parts.append(f"{sym}:{side_int}:{qty}")

        cache_key = "|".join(sig_parts)
        now = datetime.now(IST)
        if cache_key in self._margin_cache and (now - self._margin_cache[cache_key][0]).total_seconds() < 6.0:
            return self._margin_cache[cache_key][1]

        try:
            self._throttle_rest()
            res = httpx.post(
                "https://api-t1.fyers.in/api/v3/multiorder/margin",
                headers={
                    "Authorization": f"{self.config.fyers_app_id}:{self.config.fyers_access_token}",
                    "Content-Type": "application/json",
                },
                json={"data": payload_rows},
                timeout=8.0,
            )
            if res.status_code == 200:
                body = res.json()
                if isinstance(body, dict) and body.get("s") == "ok":
                    d = body.get("data") or {}
                    total_m = float(d.get("margin_total") or d.get("margin_new_order") or 0.0)
                    avail_m = float(d.get("margin_avail") or 0.0)
                    if total_m > 0:
                        out = {
                            "required_margin": round(total_m, 2),
                            "available_margin": round(avail_m, 2) if avail_m > 0 else 0.0,
                        }
                        self._margin_cache[cache_key] = (now, out)
                        return out
        except Exception:
            pass
        return None

    def place_combination_orders(
        self,
        legs: list[dict[str, Any]],
        *,
        product_type: str = "MARGIN",
        order_type: str = "MARKET",
        price_buffer_pct: float = 0.0,
        target_net_credit: float | None = None,
    ) -> dict[str, Any]:
        """Execute a multi-leg option combination via Fyers (BUY legs placed first for hedge margin)."""
        if not self._client or not self.is_configured:
            raise RuntimeError("Fyers API is not connected. Connect your FYERS account first.")
        exp_err = self.token_expiry_error()
        if exp_err:
            raise RuntimeError(exp_err)
        if not legs:
            raise ValueError("No option legs provided for order execution.")

        p_type = "INTRADAY" if str(product_type).upper() == "INTRADAY" else "MARGIN"
        is_limit = str(order_type).upper() == "LIMIT"
        sorted_legs = sorted(legs, key=lambda l: 0 if l.get("action") == "BUY" else 1)

        total_ratio_qty = sum(max(1, int(round(float(l.get("qty") or 1)))) for l in sorted_legs)
        current_net_unit = sum(
            (-1.0 if l.get("action") == "BUY" else 1.0)
            * max(1.0, float(l.get("qty") or 1.0))
            * float(l.get("ltp") or 0.0)
            for l in sorted_legs
        )
        per_unit_delta = 0.0
        if is_limit and target_net_credit is not None and total_ratio_qty > 0:
            per_unit_delta = (float(target_net_credit) - current_net_unit) / total_ratio_qty

        orders_payload: list[dict[str, Any]] = []
        for l in sorted_legs:
            sym = str(l.get("symbol") or "").strip()
            qty = int(l.get("total_qty") or 0)
            ltp = float(l.get("ltp") or 0.0)
            if not sym or ":" not in sym:
                raise ValueError(f"Invalid Fyers option contract symbol: {sym}")
            if qty <= 0:
                raise ValueError(f"Invalid quantity for {sym}: {qty}")
            side_int = 1 if l.get("action") == "BUY" else -1
            limit_p = 0.0
            if is_limit:
                if target_net_credit is not None:
                    raw_p = max(0.05, ltp + (-per_unit_delta if side_int == 1 else per_unit_delta))
                else:
                    adj = 1.0 + (price_buffer_pct / 100.0) * (1 if side_int == 1 else -1)
                    raw_p = max(0.05, ltp * adj)
                limit_p = round(round(raw_p / 0.05) * 0.05, 2)
            orders_payload.append(
                {
                    "symbol": sym,
                    "qty": qty,
                    "type": 1 if is_limit else 2,
                    "side": side_int,
                    "productType": p_type,
                    "limitPrice": limit_p,
                    "stopPrice": 0,
                    "validity": "DAY",
                    "disclosedQty": 0,
                    "offlineOrder": False,
                }
            )

        self._throttle_rest()
        self._funds_cache = None
        order_client = self._order_client or self._client
        if len(orders_payload) == 1:
            raw_res = order_client.place_order(data=orders_payload[0])
            msg_1 = str(raw_res.get("message") or "") if isinstance(raw_res, dict) else str(raw_res)
            ok_count = 1 if (isinstance(raw_res, dict) and raw_res.get("s") == "ok") else 0
            if ok_count == 0 and "whitelisted" in msg_1.lower():
                raise RuntimeError(f"Fyers order failed: {msg_1}")
            leg_results = [
                {
                    "symbol": orders_payload[0]["symbol"],
                    "action": "BUY" if orders_payload[0]["side"] == 1 else "SELL",
                    "qty": orders_payload[0]["qty"],
                    "status": "OK" if ok_count == 1 else "REJECTED",
                    "order_id": str(raw_res.get("id") or "") if isinstance(raw_res, dict) else "",
                    "message": msg_1,
                }
            ]
            return {
                "ok": ok_count == 1,
                "placed": ok_count,
                "total": 1,
                "results": leg_results,
            }

        raw_res = order_client.place_basket_orders(data=orders_payload)
        items = raw_res.get("data") if isinstance(raw_res, dict) and isinstance(raw_res.get("data"), list) else []
        leg_results: list[dict[str, Any]] = []
        ok_count = 0
        for idx, order_req in enumerate(orders_payload):
            body = (items[idx].get("body") if idx < len(items) and isinstance(items[idx], dict) else None) or {}
            status_code = items[idx].get("statusCode") if idx < len(items) and isinstance(items[idx], dict) else None
            is_ok = (body.get("s") == "ok") or (status_code == 200 and body.get("id"))
            if is_ok:
                ok_count += 1
            leg_results.append(
                {
                    "symbol": order_req["symbol"],
                    "action": "BUY" if order_req["side"] == 1 else "SELL",
                    "qty": order_req["qty"],
                    "status": "OK" if is_ok else "REJECTED",
                    "order_id": str(body.get("id") or ""),
                    "message": str(body.get("message") or (raw_res.get("message") if isinstance(raw_res, dict) else "") or ""),
                }
            )
        if ok_count == 0:
            first_msg = next((r["message"] for r in leg_results if r.get("message")), "")
            if not first_msg and isinstance(raw_res, dict):
                first_msg = str(raw_res.get("message") or "")
            if "whitelisted" in first_msg.lower():
                raise RuntimeError(f"Fyers basket order failed: {first_msg}")
        if not items and isinstance(raw_res, dict):
            msg = str(raw_res.get("message") or raw_res)
            if raw_res.get("s") != "ok":
                raise RuntimeError(f"Fyers basket order failed: {msg}")
        return {
            "ok": ok_count == len(orders_payload),
            "placed": ok_count,
            "total": len(orders_payload),
            "results": leg_results,
        }

    def exit_combination_orders(
        self,
        legs: list[dict[str, Any]],
        *,
        product_type: str = "MARGIN",
        order_type: str = "MARKET",
    ) -> dict[str, Any]:
        """Square off an open option combination (BUY-to-cover original SELL legs FIRST before selling hedges)."""
        reversed_legs: list[dict[str, Any]] = []
        for l in legs:
            orig_act = "BUY" if str(l.get("action") or "").upper() == "BUY" else "SELL"
            rev_act = "SELL" if orig_act == "BUY" else "BUY"
            reversed_legs.append(
                {
                    "symbol": l.get("symbol"),
                    "action": rev_act,
                    "qty": l.get("qty"),
                    "total_qty": l.get("total_qty"),
                    "ltp": l.get("current_ltp") or l.get("ltp") or l.get("entry_ltp") or 0.0,
                }
            )
        # place_combination_orders places BUY legs first (covering shorts before closing long hedges)
        return self.place_combination_orders(
            reversed_legs,
            product_type=product_type,
            order_type=order_type,
        )

    def fetch_live_positions(self) -> dict[str, Any]:
        """Fetch open/closed Fyers netPositions + orderBook when live token is configured."""
        if not self._client or not self.is_configured:
            return {
                "connected": False,
                "error": "Connect your FYERS API to view live positions.",
                "positions": [],
                "orders": [],
                "overall": {"total_pnl": 0.0, "realized_pnl": 0.0, "unrealized_pnl": 0.0, "open_count": 0},
            }
        exp_err = self.token_expiry_error()
        if exp_err:
            return {
                "connected": False,
                "error": exp_err,
                "positions": [],
                "orders": [],
                "overall": {"total_pnl": 0.0, "realized_pnl": 0.0, "unrealized_pnl": 0.0, "open_count": 0},
            }
        if os.getenv("STRATDESK_DISABLE_FYERS_NETWORK") == "1":
            return {
                "connected": True,
                "error": None,
                "positions": [],
                "orders": [],
                "overall": {"total_pnl": 0.0, "realized_pnl": 0.0, "unrealized_pnl": 0.0, "open_count": 0},
            }
        try:
            self._throttle_rest()
            pos_res = self._client.positions()
            if not isinstance(pos_res, dict) or pos_res.get("s") != "ok":
                msg = (pos_res.get("message") if isinstance(pos_res, dict) else str(pos_res)) or "Failed to load Fyers positions"
                return {
                    "connected": False,
                    "error": msg,
                    "positions": [],
                    "orders": [],
                    "overall": {"total_pnl": 0.0, "realized_pnl": 0.0, "unrealized_pnl": 0.0, "open_count": 0},
                }

            net_rows = pos_res.get("netPositions") or []
            ov = pos_res.get("overall") or {}
            out_pos: list[dict[str, Any]] = []
            open_cnt = 0
            for r in net_rows:
                net_qty = int(r.get("netQty") or 0)
                if net_qty != 0:
                    open_cnt += 1
                side_i = int(r.get("side") or (1 if net_qty > 0 else -1 if net_qty < 0 else 0))
                out_pos.append(
                    {
                        "id": str(r.get("id") or f"{r.get('symbol')}-{r.get('productType', 'MARGIN')}"),
                        "symbol": str(r.get("symbol") or ""),
                        "product_type": str(r.get("productType") or ""),
                        "side": "BUY" if side_i > 0 else ("SELL" if side_i < 0 else "FLAT"),
                        "net_qty": net_qty,
                        "qty": int(r.get("qty") or abs(net_qty)),
                        "avg_price": round(float(r.get("avgPrice") or r.get("netAvg") or r.get("buyAvg") or r.get("sellAvg") or 0.0), 2),
                        "ltp": round(float(r.get("ltp") or 0.0), 2),
                        "pl": round(float(r.get("pl") or 0.0), 2),
                        "realized": round(float(r.get("realized_profit") or 0.0), 2),
                        "unrealized": round(float(r.get("unrealized_profit") or 0.0), 2),
                    }
                )

            orders_out: list[dict[str, Any]] = []
            try:
                self._throttle_rest()
                ob_res = self._client.orderbook()
                if isinstance(ob_res, dict) and ob_res.get("s") == "ok":
                    for o in (ob_res.get("orderBook") or [])[:40]:
                        orders_out.append(
                            {
                                "id": str(o.get("id") or ""),
                                "symbol": str(o.get("symbol") or ""),
                                "side": "BUY" if int(o.get("side") or 1) == 1 else "SELL",
                                "qty": int(o.get("qty") or 0),
                                "filled_qty": int(o.get("filledQty") or 0),
                                "limit_price": round(float(o.get("limitPrice") or o.get("tradedPrice") or 0.0), 2),
                                "traded_price": round(float(o.get("tradedPrice") or 0.0), 2),
                                "product_type": str(o.get("productType") or ""),
                                "status": str(o.get("status") or ""),
                                "message": str(o.get("message") or ""),
                                "time": str(o.get("orderDateTime") or ""),
                            }
                        )
            except Exception:
                pass

            return {
                "connected": True,
                "error": None,
                "positions": out_pos,
                "orders": orders_out,
                "overall": {
                    "total_pnl": round(float(ov.get("pl_total") or sum(x["pl"] for x in out_pos)), 2),
                    "realized_pnl": round(float(ov.get("pl_realized") or 0.0), 2),
                    "unrealized_pnl": round(float(ov.get("pl_unrealized") or 0.0), 2),
                    "open_count": int(ov.get("count_open") if ov.get("count_open") is not None else open_cnt),
                },
            }
        except Exception as exc:
            return {
                "connected": False,
                "error": str(exc),
                "positions": [],
                "orders": [],
                "overall": {"total_pnl": 0.0, "realized_pnl": 0.0, "unrealized_pnl": 0.0, "open_count": 0},
            }

    def exit_live_position(self, position_id: str | None = None) -> dict[str, Any]:
        """Square off one Fyers position ID or all open Fyers positions."""
        if not self._client or not self.is_configured:
            raise RuntimeError("Fyers API is not connected.")
        exp_err = self.token_expiry_error()
        if exp_err:
            raise RuntimeError(exp_err)
        self._throttle_rest()
        payload = {"id": position_id.strip()} if (position_id and position_id.strip()) else {"exit_all": 1}
        order_client = self._order_client or self._client
        res = order_client.exit_positions(data=payload)
        if not isinstance(res, dict) or res.get("s") != "ok":
            raise RuntimeError(str((res.get("message") if isinstance(res, dict) else res) or "Exit position failed"))
        self._funds_cache = None
        return {"ok": True, "message": str(res.get("message") or "Position exit submitted")}

    # ------------------------------------------------------------------
    # Quotes (Fyers WebSocket ticks + cached REST fallback)
    # ------------------------------------------------------------------
    def fetch_quotes(self, symbols: list[str], *, subscribe_ws: bool = True) -> dict[str, dict[str, float]]:
        if not symbols:
            return {}
        now = datetime.now(IST)
        valid_indian = [
            s for s in dict.fromkeys(symbols)
            if isinstance(s, str) and (s.startswith("NSE:") or s.startswith("BSE:")) and " " not in s
        ]
        if valid_indian and subscribe_ws:
            self.subscribe_symbols(valid_indian, pin=True)

        out: dict[str, dict[str, float]] = {}
        missing: list[str] = []
        quote_ttl = 45.0 if not subscribe_ws else 20.0

        with self._lock:
            for s in valid_indian:
                if s in self._ws_ticks and self._ws_ticks[s]["ltp"] > 0:
                    t = self._ws_ticks[s]
                    cached_q = self._quote_cache.get(s, (None, {}))[1]
                    low_val = float(t.get("low") or 0.0) or float(cached_q.get("low") or t["ltp"])
                    high_val = float(t.get("high") or 0.0) or float(cached_q.get("high") or t["ltp"])
                    vol_val = int(t.get("volume") or 0) or int(cached_q.get("volume") or 0)
                    atp_val = float(cached_q.get("atp") or t["ltp"])
                    out[s] = {
                        "ltp": round(t["ltp"], 2),
                        "change": round(t["change"], 2),
                        "change_pct": round(t["change_pct"], 2),
                        "low": round(min(low_val, t["ltp"]), 2),
                        "high": round(max(high_val, t["ltp"]), 2),
                        "volume": vol_val,
                        "atp": round(atp_val, 2),
                    }
                elif s in self._quote_cache:
                    ts, q = self._quote_cache[s]
                    if (now - ts).total_seconds() < quote_ttl:
                        out[s] = q
                    else:
                        missing.append(s)
                else:
                    missing.append(s)

        expiry_msg = self.token_expiry_error()
        if expiry_msg:
            if self.refresh_access_token():
                expiry_msg = self.token_expiry_error()
            if expiry_msg:
                self._last_error = expiry_msg
                return out

        if missing and self._client and (self._rest_blocked_until is None or now >= self._rest_blocked_until):
            for i in range(0, len(missing), 50):
                chunk = missing[i : i + 50]
                self._throttle_rest()
                res = self._client.quotes(data={"symbols": ",".join(chunk)})
                if not isinstance(res, dict) or res.get("s") != "ok":
                    msg = str(res.get("message") if isinstance(res, dict) else res or "")
                    if "second" in msg.lower():
                        time.sleep(1.1)
                        self._throttle_rest()
                        res = self._client.quotes(data={"symbols": ",".join(chunk)})
                if not isinstance(res, dict) or res.get("s") != "ok":
                    msg = res.get("message") if isinstance(res, dict) else str(res)
                    code = res.get("code") if isinstance(res, dict) else None
                    self._apply_rest_cooldown(code, msg, now)
                    break
                for item in res.get("d", []):
                    sym = str(item.get("n") or "")
                    v = item.get("v") or {}
                    if v.get("s") == "error" or not sym:
                        continue
                    ltp = float(v.get("lp") or v.get("ltp") or 0.0)
                    if ltp <= 0:
                        continue
                    chg = float(v.get("ch") or 0.0)
                    chg_pct = float(v.get("chp") or 0.0)
                    low_p = float(v.get("low_price") or ltp)
                    high_p = float(v.get("high_price") or ltp)
                    vol_p = int(v.get("volume") or 0)
                    atp_p = float(v.get("atp") or ltp)
                    q_obj = {
                        "ltp": round(ltp, 2),
                        "change": round(chg, 2),
                        "change_pct": round(chg_pct, 2),
                        "low": round(min(low_p, ltp), 2),
                        "high": round(max(high_p, ltp), 2),
                        "volume": vol_p,
                        "atp": round(atp_p, 2),
                    }
                    out[sym] = q_obj
                    with self._lock:
                        self._quote_cache[sym] = (now, q_obj)

        # Preserve last known Fyers quote for any missing symbol during REST cooldown
        with self._lock:
            for s in missing:
                if s not in out and s in self._quote_cache:
                    out[s] = self._quote_cache[s][1]
        return out

    # ------------------------------------------------------------------
    # Cached + Streaming Option Chain
    # ------------------------------------------------------------------
    def _build_master_ws_snapshot(
        self,
        u_key: str,
        expiry_token: str | None,
        err_msg: str | None = None,
        *,
        subscribe_options: bool = True,
    ) -> OptionChainSnapshot | None:
        bucket = self._master_by_under.get(u_key)
        if not bucket:
            return None
        spec = INDICES.get(u_key)
        fyers_sym = spec.fyers_symbol if spec else f"NSE:{u_key}-EQ"
        step = spec.step if spec else 50
        exchange = spec.exchange if spec else "NSE"
        lot_size = int(bucket.get("lot") or (spec.lot_size if spec else 1))

        now_ist = datetime.now(IST)
        today_date = now_ist.date()
        expiries: list[ExpiryInfo] = []
        raw_exps = sorted(bucket.get("expiries", {}).values(), key=lambda x: int(x["token"]))
        for item in raw_exps[:8]:
            tok = str(item["token"])
            dte = 0
            label = str(item.get("disp") or tok)
            try:
                dt = datetime.strptime(label, "%d %b %Y").date()
                dte = max(0, (dt - today_date).days)
                label = f"{dt.strftime('%d %b')} - {dte}d"
            except Exception:
                pass
            if dte >= 0:
                expiries.append(ExpiryInfo(label=label, dte=dte, token=tok, flag=str(item.get("flag") or "W")))
        if not expiries:
            return None

        selected_exp = expiries[0]
        if expiry_token:
            for e in expiries:
                if e.token == str(expiry_token) or e.label == str(expiry_token):
                    selected_exp = e
                    break

        with self._lock:
            ws_spot_tick = self._ws_ticks.get(fyers_sym)
            ws_vix_tick = self._ws_ticks.get(INDIA_VIX_SYM)
        spot = float(ws_spot_tick["ltp"]) if ws_spot_tick and ws_spot_tick["ltp"] > 0 else 0.0
        chg = float(ws_spot_tick["change"]) if ws_spot_tick else 0.0
        chg_pct = float(ws_spot_tick["change_pct"]) if ws_spot_tick else 0.0

        exp_strikes_map: dict[str, dict[str, str]] = bucket.get("strikes", {}).get(selected_exp.token, {})
        all_k = sorted(int(k) for k in exp_strikes_map.keys())
        if len(all_k) >= 2 and u_key not in INDICES:
            step = max(1, all_k[1] - all_k[0])
        if spot > 0 and all_k:
            atm = min(all_k, key=lambda x: abs(x - spot))
        elif all_k:
            atm = all_k[len(all_k) // 2]
        else:
            atm = 0

        if atm in all_k:
            idx = all_k.index(atm)
            lo = max(0, idx - 24)
            hi = min(len(all_k), idx + 25)
            window_k = all_k[lo:hi]
        else:
            window_k = all_k[:49]

        sub_syms: list[str] = [fyers_sym, INDIA_VIX_SYM]
        strikes: dict[int, StrikeData] = {}
        atm_pos = window_k.index(atm) if atm in window_k else len(window_k) // 2
        for pos, k in enumerate(window_k):
            pair = exp_strikes_map.get(str(k), {})
            c_sym = pair.get("CE", "")
            p_sym = pair.get("PE", "")
            if abs(pos - atm_pos) <= 10:
                if c_sym:
                    sub_syms.append(c_sym)
                if p_sym:
                    sub_syms.append(p_sym)
            strikes[k] = StrikeData(strike=k, call_symbol=c_sym, put_symbol=p_sym)
        if subscribe_options:
            # Also subscribe Next Week (expiries[1]) near-ATM strikes so Next Straddle updates live
            if len(expiries) >= 2:
                nxt_map = bucket.get("strikes", {}).get(expiries[1].token, {})
                for dk in (-step, 0, step):
                    npair = nxt_map.get(str(atm + dk), {})
                    if npair.get("CE"):
                        sub_syms.append(npair["CE"])
                    if npair.get("PE"):
                        sub_syms.append(npair["PE"])
            self.subscribe_symbols(sub_syms, replace_options=True, owner_index=u_key)
        else:
            self.subscribe_symbols([fyers_sym, INDIA_VIX_SYM])

        snap = OptionChainSnapshot(
            index_key=u_key,
            exchange=exchange,
            spot=round(spot, 2),
            change=round(chg, 2),
            change_pct=round(chg_pct, 2),
            atm_strike=atm,
            atm_straddle=0.0,
            dte=selected_exp.dte,
            step=step,
            lot_size=lot_size,
            vix=round(float(ws_vix_tick["ltp"]), 2) if ws_vix_tick else 0.0,
            pcr=0.0,
            selected_expiry=selected_exp.label,
            expiries=expiries,
            strikes=strikes,
            source="fyers",
            timestamp=now_ist.strftime("%I:%M:%S %p"),
            market_open=_is_market_hours(now_ist),
            error=err_msg,
        )
        self.apply_ws_ticks(snap)
        if len(expiries) >= 2 and atm > 0:
            nxt_tok = expiries[1].token
            nxt_map = bucket.get("strikes", {}).get(nxt_tok, {})
            npair = nxt_map.get(str(atm), {})
            ce_s, pe_s = npair.get("CE", ""), npair.get("PE", "")
            with self._lock:
                ce_t = self._ws_ticks.get(ce_s)
                pe_t = self._ws_ticks.get(pe_s)
                nxt_cached = self._chain_cache.get((u_key, nxt_tok))
            if ce_t and pe_t and ce_t["ltp"] > 0 and pe_t["ltp"] > 0:
                snap.next_straddle = round(ce_t["ltp"] + pe_t["ltp"], 2)
                snap.next_straddle_chg = round(ce_t["change"] + pe_t["change"], 2)
            elif nxt_cached and nxt_cached[1].atm_straddle > 0:
                snap.next_straddle = round(nxt_cached[1].atm_straddle, 2)
                snap.next_straddle_chg = round(nxt_cached[1].current_straddle_chg, 2)
            if snap.next_straddle > 0 and snap.current_straddle > 0:
                snap.straddle_diff = round(snap.next_straddle - snap.current_straddle, 2)
                snap.straddle_diff_chg = round(snap.next_straddle_chg - snap.current_straddle_chg, 2)
        return snap

    def fetch_chain(
        self,
        index_key: str,
        expiry_token: str | None = None,
        strike_count: int = 24,
        *,
        max_age_seconds: float | None = None,
        fetch_next_straddle: bool = True,
        subscribe_options: bool = True,
    ) -> OptionChainSnapshot:
        if not self._client:
            raise RuntimeError("Fyers credentials not configured.")

        expiry_msg = self.token_expiry_error()
        if expiry_msg:
            if self.refresh_access_token():
                expiry_msg = self.token_expiry_error()
            if expiry_msg:
                self._last_error = expiry_msg
                raise RuntimeError(expiry_msg)

        self.start_stream()
        u_key = index_key.upper()
        req_tok = str(expiry_token or "")
        if req_tok.startswith("sim_"):
            req_tok = ""
        now_ist = datetime.now(IST)
        ws_healthy = self._ws_connected and self.ws_tick_count > 10
        default_ttl = 35.0 if ws_healthy else (20.0 if _is_market_hours(now_ist) else 60.0)
        ttl = max_age_seconds if max_age_seconds is not None else default_ttl

        # 1. Serve fresh cached Fyers chain + live WebSocket tick overlay (0 REST calls)
        with self._lock:
            cached = self._chain_cache.get((u_key, req_tok))
        if cached is not None:
            cached_at, cached_snap = cached
            age = (now_ist - cached_at).total_seconds()
            enough_strikes = len(cached_snap.strikes) >= min(strike_count * 2, 21)
            in_cooldown = self._rest_blocked_until is not None and now_ist < self._rest_blocked_until
            if (age < ttl or in_cooldown) and (enough_strikes or in_cooldown):
                snap_copy = copy.deepcopy(cached_snap)
                if in_cooldown and self._last_error:
                    err_l = self._last_error.lower()
                    if not ws_healthy or "token" in err_l or "expired" in err_l:
                        snap_copy.error = f"{self._last_error} (Fyers WebSocket active)"
                return self.apply_ws_ticks(snap_copy)

        # 2. If REST is cooling down due to -360 daily limit, return last real Fyers cache or master+WS
        if self._rest_blocked_until is not None and now_ist < self._rest_blocked_until:
            ws_snap = self._build_master_ws_snapshot(
                u_key,
                req_tok or None,
                self._last_error,
                subscribe_options=subscribe_options,
            )
            if ws_snap is not None:
                return ws_snap
            raise RuntimeError(self._last_error or "Fyers REST rate-limit cooldown active")

        if u_key in INDICES:
            spec = INDICES[u_key]
            fyers_sym = spec.fyers_symbol
            step = spec.step
            lot_size = spec.lot_size
            exchange = spec.exchange
            default_spot = spec.default_spot
            label_key = u_key
        else:
            fyers_sym = u_key if ":" in u_key else f"NSE:{u_key}-EQ"
            step = 10
            lot_size = 1
            exchange = fyers_sym.split(":", 1)[0]
            default_spot = 0.0
            label_key = fyers_sym.split(":", 1)[-1].replace("-EQ", "")

        payload: dict[str, Any] = {
            "symbol": fyers_sym,
            "strikecount": min(50, max(10, strike_count)),
        }
        if req_tok:
            payload["timestamp"] = req_tok

        self._throttle_rest()
        res = self._client.optionchain(data=payload)
        if not isinstance(res, dict) or res.get("s") != "ok":
            msg = res.get("message") if isinstance(res, dict) else str(res)
            code = res.get("code") if isinstance(res, dict) else None
            self._last_error = msg or "Fyers optionchain error"
            self._apply_rest_cooldown(code, self._last_error, now_ist)
            # Reuse last real Fyers snapshot or Symbol Master + WebSocket before raising
            with self._lock:
                fallback_cached = self._chain_cache.get((u_key, req_tok)) or self._chain_cache.get((u_key, ""))
            if fallback_cached is not None:
                snap_copy = copy.deepcopy(fallback_cached[1])
                snap_copy.error = f"Fyers API notice: {self._last_error}"
                return self.apply_ws_ticks(snap_copy)
            ws_snap = self._build_master_ws_snapshot(u_key, req_tok or None, f"Fyers API notice: {self._last_error}")
            if ws_snap is not None:
                return ws_snap
            raise RuntimeError(self._last_error)

        self._last_error = None
        self._rest_blocked_until = None
        data = res.get("data", {})
        raw_chain: list[dict[str, Any]] = data.get("optionsChain", [])
        raw_expiries: list[dict[str, Any]] = data.get("expiryData", [])
        vix_data: dict[str, Any] = data.get("indiavixData", {})

        today_date = now_ist.date()
        expiries: list[ExpiryInfo] = []
        for item in raw_expiries[:8]:
            date_str = str(item.get("date", ""))
            epoch_str = str(item.get("expiry", ""))
            flag = str(item.get("expiry_flag", "W"))
            dte = 0
            label = date_str
            try:
                dt = datetime.strptime(date_str, "%d-%m-%Y").date()
                dte = max(0, (dt - today_date).days)
                label = f"{dt.strftime('%d %b')} - {dte}d"
            except Exception:
                pass
            expiries.append(ExpiryInfo(label=label, dte=dte, token=epoch_str, flag=flag))

        selected_exp = expiries[0] if expiries else ExpiryInfo(label="Current", dte=0, token="")
        if req_tok and expiries:
            for e in expiries:
                if e.token == req_tok or e.label == req_tok:
                    selected_exp = e
                    break

        spot = default_spot
        change = 0.0
        change_pct = 0.0
        strikes: dict[int, StrikeData] = {}
        ltp_changes: dict[tuple[int, str], float] = {}
        opt_symbols: list[str] = [fyers_sym, INDIA_VIX_SYM]

        for row in raw_chain:
            k_raw = row.get("strike_price", -1)
            opt_type = str(row.get("option_type", "")).upper()
            if k_raw == -1 or opt_type == "":
                spot = float(row.get("ltp") or row.get("fp") or spot)
                change = float(row.get("ltpch") or 0.0)
                change_pct = float(row.get("ltpchp") or 0.0)
                continue

            k = int(round(float(k_raw)))
            entry = strikes.setdefault(k, StrikeData(strike=k))
            ltp = float(row.get("ltp") or 0.0)
            ltp_ch = float(row.get("ltpch") or 0.0)
            bid = float(row.get("bid") or ltp)
            ask = float(row.get("ask") or ltp)
            delta_v = float(row.get("delta") or 0.0)
            oi = int(row.get("oi") or 0)
            oich = int(row.get("oich") or 0)
            vol = int(row.get("volume") or 0)
            iv = float(row.get("iv") or 0.0)
            sym = str(row.get("symbol") or "")

            ltp_changes[(k, opt_type)] = ltp_ch
            if opt_type == "CE":
                entry.call_ltp = ltp
                entry.call_chg = ltp_ch
                entry.call_bid = bid
                entry.call_ask = ask
                entry.call_delta = delta_v
                entry.call_oi = oi
                entry.call_oich = oich
                entry.call_volume = vol
                entry.call_iv = iv
                entry.call_symbol = sym
            elif opt_type == "PE":
                entry.put_ltp = ltp
                entry.put_chg = ltp_ch
                entry.put_bid = bid
                entry.put_ask = ask
                entry.put_delta = delta_v
                entry.put_oi = oi
                entry.put_oich = oich
                entry.put_volume = vol
                entry.put_iv = iv
                entry.put_symbol = sym

        sorted_k = sorted(strikes.keys())
        if len(sorted_k) >= 2 and u_key not in INDICES:
            step = max(1, sorted_k[1] - sorted_k[0])

        atm = int(round(spot / max(1, step)) * max(1, step))
        if strikes:
            atm = min(strikes.keys(), key=lambda x: abs(x - spot))

        # Subscribe ATM +- 10 strikes (21 strikes) to FyersDataSocket within 100-symbol Standard plan cap
        if atm in sorted_k:
            idx_atm = sorted_k.index(atm)
            for k in sorted_k[max(0, idx_atm - 10) : min(len(sorted_k), idx_atm + 11)]:
                st_row = strikes[k]
                if st_row.call_symbol:
                    opt_symbols.append(st_row.call_symbol)
                if st_row.put_symbol:
                    opt_symbols.append(st_row.put_symbol)
        if subscribe_options:
            self.subscribe_symbols(opt_symbols, replace_options=True, owner_index=u_key)
        else:
            self.subscribe_symbols([fyers_sym, INDIA_VIX_SYM])

        atm_row = strikes.get(atm)
        atm_straddle = atm_row.straddle if atm_row else 0.0
        atm_straddle_chg = round(
            ltp_changes.get((atm, "CE"), 0.0) + ltp_changes.get((atm, "PE"), 0.0), 2
        )
        atm_straddle_prev = atm_straddle - atm_straddle_chg
        atm_straddle_chg_pct = (
            round((atm_straddle_chg / atm_straddle_prev) * 100.0, 2)
            if atm_straddle_prev > 0
            else 0.0
        )

        call_oi_tot = float(data.get("callOi") or sum(s.call_oi for s in strikes.values()))
        put_oi_tot = float(data.get("putOi") or sum(s.put_oi for s in strikes.values()))
        pcr = round(put_oi_tot / max(1.0, call_oi_tot), 2)
        vix = float(vix_data.get("ltp") or 0.0)
        vix_chg = float(vix_data.get("ltpch") or 0.0)
        vix_chg_pct = float(vix_data.get("ltpchp") or 0.0)

        snap = OptionChainSnapshot(
            index_key=label_key,
            exchange=exchange,
            spot=round(spot, 2),
            change=round(change, 2),
            change_pct=round(change_pct, 2),
            atm_strike=atm,
            atm_straddle=round(atm_straddle, 2),
            dte=selected_exp.dte,
            step=step,
            lot_size=lot_size,
            vix=round(vix, 2),
            pcr=pcr,
            selected_expiry=selected_exp.label,
            current_straddle=round(atm_straddle, 2),
            current_straddle_chg=round(atm_straddle_chg, 2),
            current_straddle_chg_pct=round(atm_straddle_chg_pct, 2),
            vix_chg=round(vix_chg, 2),
            vix_chg_pct=round(vix_chg_pct, 2),
            expiries=expiries,
            strikes=strikes,
            source="fyers",
            timestamp=now_ist.strftime("%I:%M:%S %p"),
            market_open=_is_market_hours(now_ist),
        )

        # Save in cache before populating paired Current/Next straddles from cache
        with self._lock:
            self._chain_cache[(u_key, selected_exp.token)] = (now_ist, snap)
            if not req_tok or (expiries and selected_exp.token == expiries[0].token):
                self._chain_cache[(u_key, "")] = (now_ist, snap)

        # Reuse cached Current/Next expiry chain (only fetch Week 2 once every 30s if missing)
        if fetch_next_straddle and len(expiries) >= 2:
            cur_tok = expiries[0].token
            nxt_tok = expiries[1].token
            cur_snap = snap if selected_exp.token == cur_tok else self.fetch_chain(
                u_key, cur_tok, strike_count=24, max_age_seconds=30.0, fetch_next_straddle=False
            )
            nxt_snap = snap if selected_exp.token == nxt_tok else self.fetch_chain(
                u_key, nxt_tok, strike_count=24, max_age_seconds=30.0, fetch_next_straddle=False
            )
            snap.current_straddle = round(cur_snap.atm_straddle, 2)
            snap.current_straddle_chg = round(cur_snap.current_straddle_chg, 2)
            snap.current_straddle_chg_pct = round(cur_snap.current_straddle_chg_pct, 2)
            snap.next_straddle = round(nxt_snap.atm_straddle, 2)
            snap.next_straddle_chg = round(nxt_snap.current_straddle_chg, 2)
            snap.next_straddle_chg_pct = round(nxt_snap.current_straddle_chg_pct, 2)
            snap.straddle_diff = round(snap.next_straddle - snap.current_straddle, 2)
            snap.straddle_diff_chg = round(snap.next_straddle_chg - snap.current_straddle_chg, 2)
            prev_diff = snap.straddle_diff - snap.straddle_diff_chg
            snap.straddle_diff_chg_pct = (
                round((snap.straddle_diff_chg / abs(prev_diff)) * 100.0, 2)
                if snap.next_straddle and prev_diff != 0
                else 0.0
            )

        self.apply_ws_ticks(snap)
        self._save_disk_cache()
        return snap
