"""FastAPI localhost server for NSE/BSE Live Option Strategy Matrices."""

from __future__ import annotations

import asyncio
import csv
import io
import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.charting import fetch_ohlcv
from app.config import BASE_DIR, INDEX_ORDER, INDICES, RuntimeConfig
from app.data_hub import DataHub
from app.journal import TradingJournalStore
from app.movers import INDEX_MOVERS_META, build_index_movers_payload, get_mover_symbols
from app.order_block import (
    FNO_SYMBOLS,
    FNO_UNIVERSE,
    compute_order_block_flow,
    compute_stock_ob_detail,
)
from app.positions import LiveComboStore, PaperPositionStore
from app.providers.fii_dii_provider import FiiDiiProvider
from app.strategies import compute_all_matrices, compute_payoff, scan_opportunities
from app.tools import compute_tools_payload
from app.users import (
    SESSION_COOKIE_NAME,
    SESSION_TTL_SECONDS,
    AllowedUser,
    UserAccessStore,
    send_access_email,
)
from app.watchlist import POPULAR_STOCKS, WatchlistStore, infer_full_name, infer_label, normalize_symbol

STATIC_DIR = BASE_DIR / "static"

config = RuntimeConfig.load()
hub = DataHub(config)
watchlists = WatchlistStore()
fii_dii = FiiDiiProvider()
journal = TradingJournalStore()
paper_positions = PaperPositionStore()
live_combos = LiveComboStore()
users = UserAccessStore(secret_override=config.auth_secret or config.admin_key)
if config.admin_email:
    users.ensure_admin_email(config.admin_email, password=config.admin_password)

_user_hubs: dict[str, tuple[tuple[str, str, str], DataHub]] = {}


def _hub_for_user(user: AllowedUser | None) -> DataHub:
    if not user or not user.has_live_broker():
        return hub
    fp = (user.broker, user.broker_app_id, user.broker_access_token)
    cached = _user_hubs.get(user.email)
    if cached and cached[0] == fp:
        return cached[1]
    if cached:
        try:
            cached[1].fyers.stop_stream()
        except Exception:
            pass
    u_cfg = RuntimeConfig(
        fyers_app_id=user.broker_app_id,
        fyers_secret_id=user.broker_secret_id,
        fyers_redirect_uri=user.broker_redirect_uri or config.fyers_redirect_uri,
        fyers_access_token=user.broker_access_token,
        data_source="fyers",
        poll_interval_seconds=config.poll_interval_seconds,
        public_view_mode=config.public_view_mode,
        require_auth=config.require_auth,
    )
    u_hub = DataHub(u_cfg)
    _user_hubs[user.email] = (fp, u_hub)
    return u_hub


def _hub_for_request(request: Request | None) -> DataHub:
    if request is None:
        return hub
    return _hub_for_user(_current_session_user(request))

app = FastAPI(title="www.Quantminds.in — NSE/BSE Live Option Sheets", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class _OrderRelayManager:
    """Manages an authenticated cloud-to-local WebSocket relay for static-IP Fyers order execution."""

    def __init__(self) -> None:
        self._ws: WebSocket | None = None
        self._relay_ip: str = ""
        self._pending: dict[str, asyncio.Future[dict[str, Any]]] = {}

    @property
    def is_connected(self) -> bool:
        return self._ws is not None

    @property
    def relay_ip(self) -> str:
        return self._relay_ip

    def attach(self, ws: WebSocket, relay_ip: str = "") -> None:
        self._ws = ws
        self._relay_ip = relay_ip

    def detach(self, ws: WebSocket) -> None:
        if self._ws is ws:
            self._ws = None
            self._relay_ip = ""
            for fut in self._pending.values():
                if not fut.done():
                    fut.set_exception(RuntimeError("Local order relay disconnected."))
            self._pending.clear()

    def resolve(self, msg: dict[str, Any]) -> None:
        rid = str(msg.get("req_id") or "")
        fut = self._pending.pop(rid, None)
        if fut and not fut.done():
            fut.set_result(msg)

    async def dispatch(self, action: str, payload: dict[str, Any], *, timeout: float = 20.0) -> dict[str, Any]:
        if not self._ws:
            raise RuntimeError("No local order relay connected.")
        import uuid

        rid = uuid.uuid4().hex[:12]
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[dict[str, Any]] = loop.create_future()
        self._pending[rid] = fut
        try:
            await self._ws.send_json({"req_id": rid, "action": action, "payload": payload})
            resp = await asyncio.wait_for(fut, timeout=timeout)
            if not resp.get("ok"):
                raise RuntimeError(str(resp.get("error") or "Relayed order execution failed."))
            out = dict(resp.get("result") or {})
            out["relayed_via"] = f"local_relay ({self._relay_ip or 'PC'})"
            return out
        finally:
            self._pending.pop(rid, None)


_order_relay = _OrderRelayManager()


async def _execute_fyers_order_with_relay(
    trade_hub: DataHub,
    action: str,
    **kwargs: Any,
) -> dict[str, Any]:
    """Run Fyers order directly (or via FYERS_ORDER_PROXY_URL), falling back to connected local relay on IP rejection."""
    try:
        if action == "place_combo":
            return await asyncio.to_thread(trade_hub.fyers.place_combination_orders, **kwargs)
        if action == "exit_combo":
            return await asyncio.to_thread(trade_hub.fyers.exit_combination_orders, **kwargs)
        if action == "exit_position":
            return await asyncio.to_thread(trade_hub.fyers.exit_live_position, **kwargs)
        raise ValueError(f"Unsupported relay action: {action}")
    except Exception as exc:
        err_s = str(exc)
        if "whitelisted" in err_s.lower() and trade_hub is hub and _order_relay.is_connected:
            return await _order_relay.dispatch(action, kwargs)
        if "whitelisted" in err_s.lower():
            raise RuntimeError(
                f"{err_s} Whitelist this IP on https://myapi.fyers.in/dashboard, configure FYERS_ORDER_PROXY_URL (static IP proxy), or keep your local Quantminds server running as an automatic Order Relay."
            ) from exc
        raise

_PUBLIC_AUTH_PATHS = {
    "/login",
    "/api/health",
    "/api/auth/session",
    "/api/auth/request-code",
    "/api/auth/verify",
    "/api/auth/change-password",
    "/api/auth/logout",
    "/api/fyers/callback",
}


def _current_session_user(request: Request) -> AllowedUser | None:
    return users.verify_session_token(request.cookies.get(SESSION_COOKIE_NAME))


def _is_https_request(request: Request) -> bool:
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").lower()
    return proto == "https"


def _cookie_domain(request: Request) -> str | None:
    host = (request.headers.get("host") or request.url.hostname or "").split(":", 1)[0].strip().lower()
    if host == "quantminds.in" or host.endswith(".quantminds.in"):
        return ".quantminds.in"
    return None


def _set_session_cookie(response: Response, request: Request, user: AllowedUser) -> None:
    token = users.create_session_token(user)
    cookie_kwargs: dict[str, Any] = {
        "key": SESSION_COOKIE_NAME,
        "value": token,
        "max_age": SESSION_TTL_SECONDS,
        "httponly": True,
        "samesite": "lax",
        "secure": _is_https_request(request),
        "path": "/",
    }
    domain = _cookie_domain(request)
    if domain:
        cookie_kwargs["domain"] = domain
    response.set_cookie(**cookie_kwargs)


@app.middleware("http")
async def _enforce_email_auth(request: Request, call_next):
    if config.require_auth:
        path = request.url.path
        if path not in _PUBLIC_AUTH_PATHS and not path.startswith("/static/"):
            user = _current_session_user(request)
            admin_key_ok = bool(
                config.admin_key
                and (
                    request.headers.get("X-Admin-Key")
                    or request.query_params.get("admin_key")
                    or ""
                ).strip()
                == config.admin_key
            )
            if not user and not admin_key_ok:
                if path.startswith("/api/"):
                    return JSONResponse(
                        status_code=401,
                        content={"detail": "Authentication required. Sign in with an authorized email on www.Quantminds.in."},
                    )
                from urllib.parse import quote

                next_target = request.url.path
                if request.url.query:
                    next_target = f"{next_target}?{request.url.query}"
                return RedirectResponse(url=f"/login?next={quote(next_target)}", status_code=302)
    return await call_next(request)


def _is_admin_authorized(request: Request) -> bool:
    if config.admin_key:
        supplied = (
            request.headers.get("X-Admin-Key")
            or request.query_params.get("admin_key")
            or ""
        ).strip()
        if supplied == config.admin_key:
            return True
    session_user = _current_session_user(request)
    if session_user and session_user.role == "admin":
        return True
    if config.require_auth or config.public_view_mode:
        return False
    return not bool(config.admin_key)


def _require_admin(request: Request) -> None:
    if not _is_admin_authorized(request):
        raise HTTPException(
            status_code=403,
            detail="Admin access required to modify Fyers credentials or data source on www.Quantminds.in.",
        )


class FyersConfigRequest(BaseModel):
    fyers_app_id: str = ""
    fyers_secret_id: str = ""
    fyers_redirect_uri: str = "http://localhost:8000/api/fyers/callback"
    fyers_access_token: str = ""
    fyers_refresh_token: str = ""
    fyers_pin: str = ""
    fyers_order_proxy_url: str = ""
    data_source: str | None = None
    poll_interval_seconds: float | None = None


class SourceSwitchRequest(BaseModel):
    data_source: str  # "fyers" | "nse" | "simulator"
    poll_interval_seconds: float | None = None


class AuthCodeRequest(BaseModel):
    auth_code_or_url: str


class WatchlistItemRequest(BaseModel):
    symbol: str
    label: str | None = None
    kind: str | None = None


class WatchlistUpdateRequest(BaseModel):
    name: str | None = None
    activate: bool = False


class WatchlistReorderRequest(BaseModel):
    symbols: list[str]


class TradeCreateRequest(BaseModel):
    date: str
    symbol: str
    strategy: str = "Custom"
    side: str = "BUY"
    qty: int = 1
    entry_price: float = 0.0
    exit_price: float = 0.0
    pnl: float | None = None
    notes: str = ""
    entry_time: str = ""
    exit_time: str = ""


class CombinationTradeRequest(BaseModel):
    index: str = "NIFTY"
    strategy: str
    side: str
    strike: int
    width: int
    ratio: str = "1:2:1"
    third_leg_offset: int = 0
    near_expiry: str | None = None
    far_expiry: str | None = None
    lots: int = 1
    product_type: str = "MARGIN"
    order_type: str = "MARKET"
    target_price: float | None = None
    mode: str = "live"  # "live" | "paper"


class AuthCodeEmailRequest(BaseModel):
    email: str


class AuthVerifyRequest(BaseModel):
    email: str = ""
    code: str = ""
    password: str = ""
    invite_token: str = ""
    remember_token: str = ""
    remember: bool = True


class SetPasswordRequest(BaseModel):
    password: str


class ChangePasswordRequest(BaseModel):
    email: str
    current_secret: str
    new_password: str


class UserBrokerConfigRequest(BaseModel):
    broker: str = "fyers"
    app_id: str = ""
    secret_id: str = ""
    access_token: str = ""
    redirect_uri: str = ""
    clear: bool = False


class AdminUserCreateRequest(BaseModel):
    email: str
    name: str = ""
    role: str = "member"
    password: str = ""
    send_email: bool = False


class AdminUserPatchRequest(BaseModel):
    email: str
    active: bool | None = None
    role: str | None = None
    name: str | None = None
    password: str | None = None
    regenerate_code: bool = False
    send_email: bool = False


class AuthSettingsRequest(BaseModel):
    require_auth: bool
    admin_email: str = ""
    site_url: str = ""


async def _build_watchlist_payload(
    slot_num: int | None = None,
    *,
    active_hub: DataHub | None = None,
) -> dict[str, Any]:
    use_hub = active_hub or hub
    target_slot = slot_num or watchlists.active_slot
    wl = watchlists.get_slot(target_slot)
    symbols = [it.symbol for it in wl.items]
    quotes = await use_hub.get_watchlist_quotes(symbols)
    items_with_quotes = []
    for it in wl.items:
        q = quotes.get(it.symbol, {"ltp": 0.0, "change": 0.0, "change_pct": 0.0, "low": 0.0, "high": 0.0})
        ltp_v = float(q.get("ltp") or 0.0)
        low_v = float(q.get("low") or ltp_v)
        high_v = float(q.get("high") or ltp_v)
        items_with_quotes.append(
            {
                "symbol": it.symbol,
                "label": it.label,
                "full_name": infer_full_name(it.symbol),
                "kind": it.kind,
                "ltp": ltp_v,
                "low": round(min(low_v, ltp_v), 2) if ltp_v else low_v,
                "high": round(max(high_v, ltp_v), 2) if ltp_v else high_v,
                "change": q["change"],
                "change_pct": q["change_pct"],
            }
        )
    summary = watchlists.all_summary()
    return {
        "active_slot": target_slot,
        "slot_name": wl.name,
        "items": items_with_quotes,
        "slots": [{"slot": s["slot"], "name": s["name"], "count": s["count"]} for s in summary["slots"]],
        "categories": summary["categories"],
        "catalog": summary["catalog"],
    }


async def _build_payload(
    index_key: str,
    params: dict[str, Any] | None = None,
    wl_slot: int | None = None,
    *,
    active_hub: DataHub | None = None,
    user: AllowedUser | None = None,
) -> dict[str, Any]:
    use_hub = active_hub or hub
    snap = use_hub.get_snapshot(index_key)
    p = params or {}
    near_tok = p.get("cal_near_expiry") or (snap.expiries[0].token if snap.expiries else None)
    far_tok = p.get("cal_far_expiry") or (
        snap.expiries[1].token if len(snap.expiries) > 1 else near_tok
    )
    near_chain = await use_hub.get_expiry_chain(index_key, near_tok)
    far_chain = await use_hub.get_expiry_chain(index_key, far_tok)
    matrices = compute_all_matrices(snap, p, near_chain=near_chain, far_chain=far_chain)

    # Keep Current Straddle, Next Straddle, and Difference synchronized with W1/W2 chains
    w1_tok = snap.expiries[0].token if snap.expiries else None
    w2_tok = snap.expiries[1].token if len(snap.expiries) > 1 else None
    w1_chain = near_chain if near_tok == w1_tok else (await use_hub.get_expiry_chain(index_key, w1_tok) if w1_tok else snap)
    w2_chain = far_chain if far_tok == w2_tok else (await use_hub.get_expiry_chain(index_key, w2_tok) if w2_tok else far_chain)

    cur_straddle = w1_chain.atm_straddle or snap.current_straddle or snap.atm_straddle
    cur_straddle_chg = w1_chain.current_straddle_chg or snap.current_straddle_chg
    cur_straddle_chg_pct = w1_chain.current_straddle_chg_pct or snap.current_straddle_chg_pct
    nxt_straddle = (w2_chain.atm_straddle if w2_tok else 0.0) or snap.next_straddle
    nxt_straddle_chg = (w2_chain.current_straddle_chg if w2_tok else 0.0) or snap.next_straddle_chg
    nxt_straddle_chg_pct = (w2_chain.current_straddle_chg_pct if w2_tok else 0.0) or snap.next_straddle_chg_pct
    diff_straddle = round(nxt_straddle - cur_straddle, 2) if nxt_straddle else snap.straddle_diff
    diff_chg = round(nxt_straddle_chg - cur_straddle_chg, 2) if nxt_straddle else snap.straddle_diff_chg
    prev_diff = diff_straddle - diff_chg
    diff_chg_pct = (
        round((diff_chg / abs(prev_diff)) * 100.0, 2)
        if nxt_straddle and prev_diff != 0
        else snap.straddle_diff_chg_pct
    )

    wl_payload = await _build_watchlist_payload(wl_slot, active_hub=use_hub)
    sectors_payload = await use_hub.get_sectors_data()
    return {
        "active_index": index_key,
        "source": snap.source,
        "configured_source": use_hub.config.data_source,
        "fyers_ready": use_hub.fyers.is_configured,
        "public_view_mode": config.public_view_mode,
        "error": snap.error or use_hub.last_error,
        "user_broker": user.broker_summary() if user else None,
        "timestamp": snap.timestamp,
        "spot": round(snap.spot, 2),
        "change": round(snap.change, 2),
        "change_pct": round(snap.change_pct, 2),
        "atm_strike": snap.atm_strike,
        "atm_straddle": round(snap.atm_straddle, 2),
        "current_straddle": round(cur_straddle, 2),
        "current_straddle_chg": round(cur_straddle_chg, 2),
        "current_straddle_chg_pct": round(cur_straddle_chg_pct, 2),
        "next_straddle": round(nxt_straddle, 2),
        "next_straddle_chg": round(nxt_straddle_chg, 2),
        "next_straddle_chg_pct": round(nxt_straddle_chg_pct, 2),
        "straddle_diff": round(diff_straddle, 2),
        "straddle_diff_chg": round(diff_chg, 2),
        "straddle_diff_chg_pct": round(diff_chg_pct, 2),
        "dte": snap.dte,
        "step": snap.step,
        "lot_size": snap.lot_size,
        "vix": round(snap.vix, 2),
        "vix_chg": round(snap.vix_chg, 2),
        "vix_chg_pct": round(snap.vix_chg_pct, 2),
        "pcr": round(snap.pcr, 2),
        "pcr_chg": round(snap.pcr_chg, 2),
        "selected_expiry": snap.selected_expiry,
        "expiries": [e.to_dict() for e in snap.expiries],
        "watchlist": use_hub.watchlist(),
        "option_chain": [s.to_dict() for s in snap.sorted_strikes()],
        "matrices": matrices,
        "custom_watchlist": wl_payload,
        "fii_dii_latest": fii_dii.get_payload().get("latest", {}),
        "sectors_summary": {
            "total_up": sectors_payload["total_up"],
            "total_down": sectors_payload["total_down"],
            "top_sector": sectors_payload["top_sector"],
            "weakest_sector": sectors_payload["weakest_sector"],
        },
        "journal_summary": journal.get_summary()["statistics"],
        "config": config.masked_dict(),
    }


@app.get("/", response_class=HTMLResponse)
async def root(request: Request) -> HTMLResponse:
    index_file = STATIC_DIR / "index.html"
    resp = HTMLResponse(
        index_file.read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-store"},
    )
    supplied_key = (request.query_params.get("admin_key") or "").strip()
    if config.admin_key and supplied_key == config.admin_key and config.admin_email:
        adm_user = users.ensure_admin_email(config.admin_email, password=config.admin_password)
        if adm_user:
            _set_session_cookie(resp, request, adm_user)
            return resp
    session_user = _current_session_user(request)
    if session_user:
        _set_session_cookie(resp, request, session_user)
    return resp


@app.get("/chart", response_class=HTMLResponse)
async def chart_terminal_page(request: Request) -> HTMLResponse:
    chart_file = STATIC_DIR / "chart.html"
    resp = HTMLResponse(
        chart_file.read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-store"},
    )
    session_user = _current_session_user(request)
    if session_user:
        _set_session_cookie(resp, request, session_user)
    return resp


@app.get("/login", response_class=HTMLResponse)
async def login_page() -> HTMLResponse:
    login_file = STATIC_DIR / "login.html"
    return HTMLResponse(
        login_file.read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/auth/session")
async def auth_session(request: Request) -> JSONResponse:
    user = _current_session_user(request)
    resp = JSONResponse(
        content={
            "require_auth": config.require_auth,
            "authenticated": bool(user),
            "is_admin": _is_admin_authorized(request),
            "user": (
                {
                    "email": user.email,
                    "name": user.name or user.email.split("@", 1)[0],
                    "role": user.role,
                    "has_password": bool(user.password_hash),
                    "broker": user.broker_summary(),
                }
                if user
                else None
            ),
            "smtp_configured": bool(config.smtp_host and config.smtp_user and config.smtp_pass),
            "site_url": config.site_url,
        }
    )
    if user:
        _set_session_cookie(resp, request, user)
    return resp


@app.post("/api/auth/request-code")
async def auth_request_code(body: AuthCodeEmailRequest, request: Request) -> dict[str, Any]:
    try:
        user, code = users.issue_otp(body.email)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    base_url = (config.site_url or str(request.base_url)).rstrip("/")
    invite_url = f"{base_url}/login?invite={user.invite_token}"
    sent, smtp_msg = await asyncio.to_thread(
        send_access_email,
        to_email=user.email,
        user_name=user.name,
        code=code,
        invite_url=invite_url,
        smtp_host=config.smtp_host,
        smtp_port=config.smtp_port,
        smtp_user=config.smtp_user,
        smtp_pass=config.smtp_pass,
        smtp_from=config.smtp_from,
        site_url=base_url,
    )
    return {
        "ok": True,
        "sent_via": "smtp" if sent else "manual",
        "message": (
            f"Verification code sent to {user.email}. Check your inbox."
            if sent
            else f"{user.email} is authorized! Enter the 6-digit Access Code or open the Invite Link shared by your Quantminds admin."
        ),
        "smtp_detail": smtp_msg if not sent else "",
    }


@app.post("/api/auth/verify")
async def auth_verify(body: AuthVerifyRequest, request: Request) -> JSONResponse:
    try:
        user = users.verify_credentials(
            raw_email=body.email,
            code=body.code,
            password=body.password,
            invite_token=body.invite_token,
            remember_token=body.remember_token,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    resp = JSONResponse(
        content={
            "ok": True,
            "remember_token": users.create_remember_token(user) if body.remember else "",
            "user": {
                "email": user.email,
                "name": user.name or user.email.split("@", 1)[0],
                "role": user.role,
                "has_password": bool(user.password_hash),
                "broker": user.broker_summary(),
            },
        }
    )
    _set_session_cookie(resp, request, user)
    return resp


@app.post("/api/auth/set-password")
async def auth_set_password(body: SetPasswordRequest, request: Request) -> JSONResponse:
    user = _current_session_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Sign in first to set your password.")
    pw = body.password.strip()
    if len(pw) < 4:
        raise HTTPException(status_code=400, detail="Password must be at least 4 characters.")
    updated = users.update_user(user.email, password=pw)
    resp = JSONResponse(
        content={
            "ok": True,
            "remember_token": users.create_remember_token(updated),
        }
    )
    _set_session_cookie(resp, request, updated)
    return resp


@app.post("/api/auth/change-password")
async def auth_change_password(body: ChangePasswordRequest, request: Request) -> JSONResponse:
    pw = body.new_password.strip()
    if len(pw) < 4:
        raise HTTPException(status_code=400, detail="New password must be at least 4 characters.")
    try:
        user = users.verify_credentials(
            raw_email=body.email,
            code=body.current_secret,
            password=body.current_secret,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    updated = users.update_user(user.email, password=pw)
    resp = JSONResponse(
        content={
            "ok": True,
            "remember_token": users.create_remember_token(updated),
            "user": {
                "email": updated.email,
                "name": updated.name or updated.email.split("@", 1)[0],
                "role": updated.role,
                "has_password": True,
                "broker": updated.broker_summary(),
            },
        }
    )
    _set_session_cookie(resp, request, updated)
    return resp


@app.get("/api/user/broker")
async def get_user_broker(request: Request) -> dict[str, Any]:
    user = _current_session_user(request)
    if not user:
        return {"authenticated": False, "broker": None}
    u_hub = _hub_for_user(user)
    return {
        "authenticated": True,
        "email": user.email,
        "broker": user.broker_summary(),
        "fyers_ready": u_hub.fyers.is_configured if user.has_live_broker() else False,
        "ws_connected": u_hub.fyers.ws_connected if user.has_live_broker() else False,
    }


@app.post("/api/user/broker")
async def save_user_broker(body: UserBrokerConfigRequest, request: Request) -> dict[str, Any]:
    user = _current_session_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Sign in with your authorized email first to connect your broker API.")
    base_url = (config.site_url or str(request.base_url)).rstrip("/")
    callback_uri = body.redirect_uri.strip() or f"{base_url}/api/user/broker/fyers/callback"
    try:
        updated = users.set_user_broker(
            user.email,
            broker=body.broker,
            app_id=body.app_id,
            secret_id=body.secret_id,
            access_token=body.access_token,
            redirect_uri=callback_uri,
            clear=body.clear,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if body.clear and user.email in _user_hubs:
        try:
            _user_hubs.pop(user.email)[1].fyers.stop_stream()
        except Exception:
            pass

    u_hub = _hub_for_user(updated)
    profile = None
    profile_error = None
    if updated.has_live_broker():
        try:
            profile = await asyncio.to_thread(u_hub.fyers.test_profile)
        except Exception as exc:
            profile_error = str(exc)

    return {
        "ok": True,
        "broker": updated.broker_summary(),
        "live_feed_active": updated.has_live_broker(),
        "profile": profile,
        "profile_error": profile_error,
    }


@app.get("/api/user/broker/fyers/auth-url")
async def user_broker_fyers_auth_url(request: Request) -> dict[str, str]:
    user = _current_session_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Sign in first to connect your Fyers API.")
    if user.broker != "fyers" or not user.broker_app_id or not user.broker_secret_id:
        raise HTTPException(status_code=400, detail="Save your Fyers App ID and Secret Key first.")
    base_url = (config.site_url or str(request.base_url)).rstrip("/")
    redirect_uri = user.broker_redirect_uri or f"{base_url}/api/user/broker/fyers/callback"
    tmp_cfg = RuntimeConfig(
        fyers_app_id=user.broker_app_id,
        fyers_secret_id=user.broker_secret_id,
        fyers_redirect_uri=redirect_uri,
    )
    from app.providers.fyers_provider import FyersProvider

    fp = FyersProvider(tmp_cfg)
    try:
        return {"auth_url": fp.generate_auth_url(), "redirect_uri": redirect_uri}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/user/broker/fyers/exchange-code")
async def user_broker_fyers_exchange(body: AuthCodeRequest, request: Request) -> dict[str, Any]:
    user = _current_session_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Sign in first.")
    raw = body.auth_code_or_url.strip()
    if not raw:
        raise HTTPException(status_code=400, detail="Paste auth_code or redirected URL.")
    auth_code = raw
    if "auth_code=" in raw:
        from urllib.parse import parse_qs, urlparse

        parsed = urlparse(raw)
        qs = parse_qs(parsed.query)
        auth_code = qs["auth_code"][0] if qs.get("auth_code") else raw.split("auth_code=", 1)[1].split("&", 1)[0]
    base_url = (config.site_url or str(request.base_url)).rstrip("/")
    tmp_cfg = RuntimeConfig(
        fyers_app_id=user.broker_app_id,
        fyers_secret_id=user.broker_secret_id,
        fyers_redirect_uri=user.broker_redirect_uri or f"{base_url}/api/user/broker/fyers/callback",
    )
    from app.providers.fyers_provider import FyersProvider

    fp = FyersProvider(tmp_cfg)
    try:
        tok = await asyncio.to_thread(fp.exchange_auth_code, auth_code)
        updated = users.set_user_broker(user.email, broker="fyers", access_token=tok)
        u_hub = _hub_for_user(updated)
        profile = await asyncio.to_thread(u_hub.fyers.test_profile)
        return {"connected": True, "broker": updated.broker_summary(), "profile": profile}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/user/broker/fyers/callback")
async def user_broker_fyers_callback(
    request: Request,
    auth_code: str | None = Query(None),
) -> RedirectResponse:
    user = _current_session_user(request)
    if not user:
        return RedirectResponse(url="/login?fyers_error=login_required")
    if not auth_code:
        return RedirectResponse(url="/?user_broker_error=missing_auth_code")
    base_url = (config.site_url or str(request.base_url)).rstrip("/")
    tmp_cfg = RuntimeConfig(
        fyers_app_id=user.broker_app_id,
        fyers_secret_id=user.broker_secret_id,
        fyers_redirect_uri=user.broker_redirect_uri or f"{base_url}/api/user/broker/fyers/callback",
    )
    from app.providers.fyers_provider import FyersProvider

    fp = FyersProvider(tmp_cfg)
    try:
        tok = await asyncio.to_thread(fp.exchange_auth_code, auth_code)
        updated = users.set_user_broker(user.email, broker="fyers", access_token=tok)
        _hub_for_user(updated)
        return RedirectResponse(url="/?user_broker_connected=1")
    except Exception as exc:
        return RedirectResponse(url=f"/?user_broker_error={str(exc)}")


@app.post("/api/auth/logout")
async def auth_logout(request: Request) -> JSONResponse:
    resp = JSONResponse(content={"ok": True})
    domain = _cookie_domain(request)
    if domain:
        resp.delete_cookie(key=SESSION_COOKIE_NAME, path="/", domain=domain)
    resp.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return resp


@app.get("/api/admin/users/sync")
async def admin_export_users_sync(request: Request) -> dict[str, Any]:
    _require_admin(request)
    return {"ok": True, "users": users.export_sync_users()}


@app.post("/api/admin/users/sync")
async def admin_import_users_sync(request: Request) -> dict[str, Any]:
    _require_admin(request)
    body = await request.json()
    records = body.get("users") if isinstance(body, dict) else []
    users.merge_sync_users(records if isinstance(records, list) else [])
    if config.admin_email:
        users.ensure_admin_email(config.admin_email, password=config.admin_password)
    return {"ok": True, "count": len(users.users), "users": users.export_sync_users()}


@app.get("/api/admin/live-combos/sync")
async def admin_export_live_combos_sync(request: Request) -> dict[str, Any]:
    _require_admin(request)
    return {"ok": True, "combos": live_combos.export_combos()}


@app.post("/api/admin/live-combos/sync")
async def admin_import_live_combos_sync(request: Request) -> dict[str, Any]:
    _require_admin(request)
    body = await request.json()
    records = body.get("combos") if isinstance(body, dict) else []
    live_combos.merge_combos(records if isinstance(records, list) else [])
    return {"ok": True, "count": len(live_combos.export_combos()), "combos": live_combos.export_combos()}


@app.get("/api/admin/users")
async def admin_list_users(request: Request) -> dict[str, Any]:
    _require_admin(request)
    base_url = (config.site_url or str(request.base_url)).rstrip("/")
    return {
        "require_auth": config.require_auth,
        "admin_email": config.admin_email,
        "site_url": base_url,
        "smtp_configured": bool(config.smtp_host and config.smtp_user and config.smtp_pass),
        "users": users.list_users(site_url=base_url),
    }


@app.post("/api/admin/users")
async def admin_add_user(body: AdminUserCreateRequest, request: Request) -> dict[str, Any]:
    _require_admin(request)
    try:
        user = users.upsert_user(
            body.email,
            name=body.name,
            role=body.role,
            active=True,
            password=body.password,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    base_url = (config.site_url or str(request.base_url)).rstrip("/")
    invite_url = f"{base_url}/login?invite={user.invite_token}"
    email_sent = False
    email_status = ""
    if body.send_email:
        email_sent, email_status = await asyncio.to_thread(
            send_access_email,
            to_email=user.email,
            user_name=user.name,
            code=user.passcode,
            invite_url=invite_url,
            smtp_host=config.smtp_host,
            smtp_port=config.smtp_port,
            smtp_user=config.smtp_user,
            smtp_pass=config.smtp_pass,
            smtp_from=config.smtp_from,
            site_url=base_url,
        )
    return {
        "ok": True,
        "user": user.public_dict(site_url=base_url),
        "email_sent": email_sent,
        "email_status": email_status,
        "users": users.list_users(site_url=base_url),
    }


@app.patch("/api/admin/users")
async def admin_update_user(body: AdminUserPatchRequest, request: Request) -> dict[str, Any]:
    _require_admin(request)
    try:
        user = users.update_user(
            body.email,
            active=body.active,
            role=body.role,
            name=body.name,
            password=body.password,
            regenerate_code=body.regenerate_code,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    base_url = (config.site_url or str(request.base_url)).rstrip("/")
    invite_url = f"{base_url}/login?invite={user.invite_token}"
    email_sent = False
    email_status = ""
    if body.send_email:
        email_sent, email_status = await asyncio.to_thread(
            send_access_email,
            to_email=user.email,
            user_name=user.name,
            code=user.passcode,
            invite_url=invite_url,
            smtp_host=config.smtp_host,
            smtp_port=config.smtp_port,
            smtp_user=config.smtp_user,
            smtp_pass=config.smtp_pass,
            smtp_from=config.smtp_from,
            site_url=base_url,
        )
    return {
        "ok": True,
        "user": user.public_dict(site_url=base_url),
        "email_sent": email_sent,
        "email_status": email_status,
        "users": users.list_users(site_url=base_url),
    }


@app.delete("/api/admin/users")
async def admin_delete_user(request: Request, email: str = Query(...)) -> dict[str, Any]:
    _require_admin(request)
    deleted = users.delete_user(email)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"User not found: {email}")
    base_url = (config.site_url or str(request.base_url)).rstrip("/")
    return {"ok": True, "users": users.list_users(site_url=base_url)}


@app.post("/api/admin/auth-settings")
async def admin_auth_settings(body: AuthSettingsRequest, request: Request) -> JSONResponse:
    _require_admin(request)
    admin_user: AllowedUser | None = None
    if body.admin_email.strip():
        try:
            admin_user = users.upsert_user(body.admin_email, name="Admin", role="admin", active=True)
            config.admin_email = admin_user.email
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    if body.require_auth and not users.has_active_admin():
        raise HTTPException(
            status_code=400,
            detail="Add at least one active Admin email before turning on Email Login Gate.",
        )

    config.require_auth = bool(body.require_auth)
    if body.site_url.strip():
        config.site_url = body.site_url.strip().rstrip("/")
    config.save()

    base_url = (config.site_url or str(request.base_url)).rstrip("/")
    resp = JSONResponse(
        content={
            "ok": True,
            "require_auth": config.require_auth,
            "admin_email": config.admin_email,
            "site_url": base_url,
            "users": users.list_users(site_url=base_url),
        }
    )
    if admin_user:
        _set_session_cookie(resp, request, admin_user)
    return resp


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "site": "www.Quantminds.in",
        "source": config.data_source,
        "fyers_ready": hub.fyers.is_configured,
        "fyers_token_expired": bool(hub.fyers.token_expiry_error()),
        "fyers_ws_connected": hub.fyers.ws_connected,
        "fyers_ws_ticks": hub.fyers.ws_tick_count,
        "fyers_rest_cooldown_sec": hub.fyers.rest_cooldown_seconds,
        "order_relay_connected": _order_relay.is_connected,
        "order_proxy_set": bool(config.fyers_order_proxy_url),
        "public_view_mode": config.public_view_mode,
        "last_error": hub.fyers.token_expiry_error() or hub.last_error,
    }


@app.get("/api/state")
async def get_state(
    request: Request,
    index: str = Query("NIFTY"),
    expiry: str | None = Query(None),
    params: str | None = Query(None),
) -> dict[str, Any]:
    idx = index.upper()
    if idx not in INDICES:
        raise HTTPException(status_code=400, detail=f"Unsupported index: {index}")
    parsed_params = json.loads(params) if params else {}
    user = _current_session_user(request)
    use_hub = _hub_for_user(user)
    await use_hub.refresh_active(idx, expiry)
    return await _build_payload(idx, parsed_params, active_hub=use_hub, user=user)


@app.get("/api/payoff")
async def get_payoff(
    request: Request,
    index: str = Query("NIFTY"),
    strategy: str = Query(...),
    side: str = Query(...),
    strike: int = Query(...),
    width: int = Query(...),
    ratio: str = Query("1:2:1"),
    third_leg_offset: int = Query(0),
    near_expiry: str | None = Query(None),
    far_expiry: str | None = Query(None),
    lots: int = Query(1, ge=1, le=100),
    product_type: str = Query("MARGIN"),
    include_margin: bool = Query(True),
) -> dict[str, Any]:
    idx = index.upper()
    if idx not in INDICES:
        raise HTTPException(status_code=400, detail=f"Unsupported index: {index}")
    user = _current_session_user(request)
    use_hub = _hub_for_user(user)
    snap = use_hub.get_snapshot(idx)
    near_chain = await use_hub.get_expiry_chain(idx, near_expiry) if near_expiry else snap
    far_chain = await use_hub.get_expiry_chain(idx, far_expiry) if far_expiry else (
        await use_hub.get_expiry_chain(idx, snap.expiries[1].token)
        if len(snap.expiries) > 1
        else snap
    )
    try:
        payoff = compute_payoff(
            near_chain,
            strategy,
            side.upper(),
            strike,
            width,
            ratio,
            third_leg_offset=third_leg_offset,
            far_chain=far_chain,
            lots=lots,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # Query live Fyers Margin + Available Funds only for caller's own broker or authorized admin
    broker_hub: DataHub | None = None
    if user and user.has_live_broker():
        broker_hub = use_hub
    elif _is_admin_authorized(request):
        broker_hub = hub

    avail_margin: float | None = None
    broker_ready = bool(broker_hub and broker_hub.fyers.is_configured and not broker_hub.fyers.token_expiry_error())
    if include_margin and broker_hub and broker_ready:
        live_m, funds_m = await asyncio.gather(
            asyncio.to_thread(broker_hub.fyers.fetch_basket_margin, payoff["legs"], product_type=product_type),
            asyncio.to_thread(broker_hub.fyers.fetch_available_margin),
        )
        if live_m and live_m.get("required_margin", 0) > 0:
            req_m = float(live_m["required_margin"])
            payoff["required_margin"] = round(req_m, 2)
            payoff["margin_benefit"] = round(max(0.0, float(payoff.get("unhedged_margin") or 0.0) - req_m), 2)
            payoff["margin_source"] = "fyers_live"
            if live_m.get("available_margin"):
                avail_margin = float(live_m["available_margin"])
        if funds_m is not None:
            avail_margin = float(funds_m)

    payoff["available_margin"] = round(avail_margin, 2) if avail_margin is not None else None
    payoff["broker_connected"] = broker_ready
    payoff["can_trade_live"] = broker_ready
    payoff["product_type"] = "INTRADAY" if str(product_type).upper() == "INTRADAY" else "MARGIN"
    return payoff


@app.post("/api/trade/execute")
async def execute_combination_trade(body: CombinationTradeRequest, request: Request) -> dict[str, Any]:
    idx = body.index.upper()
    if idx not in INDICES:
        raise HTTPException(status_code=400, detail=f"Unsupported index: {body.index}")

    user = _current_session_user(request)
    is_admin = _is_admin_authorized(request)
    mode = (body.mode or "live").strip().lower()
    if mode not in ("live", "paper"):
        raise HTTPException(status_code=400, detail="mode must be 'live' or 'paper'")

    if mode == "paper" and not (is_admin or user):
        raise HTTPException(status_code=403, detail="Sign in to log combination trades.")

    trade_hub: DataHub | None = None
    if user and user.has_live_broker():
        trade_hub = _hub_for_user(user)
    elif is_admin:
        trade_hub = hub

    if mode == "live" and not trade_hub:
        raise HTTPException(
            status_code=403,
            detail="Connect your own FYERS broker account in 🔗 My Broker to execute live trades.",
        )

    data_hub = trade_hub or _hub_for_user(user)
    snap = data_hub.get_snapshot(idx)
    near_chain = await data_hub.get_expiry_chain(idx, body.near_expiry) if body.near_expiry else snap
    far_chain = await data_hub.get_expiry_chain(idx, body.far_expiry) if body.far_expiry else (
        await data_hub.get_expiry_chain(idx, snap.expiries[1].token)
        if len(snap.expiries) > 1
        else snap
    )
    try:
        payoff = compute_payoff(
            near_chain,
            body.strategy,
            body.side.upper(),
            body.strike,
            body.width,
            body.ratio,
            third_leg_offset=body.third_leg_offset,
            far_chain=far_chain,
            lots=body.lots,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    prod = "INTRADAY" if str(body.product_type).upper() == "INTRADAY" else "MARGIN"
    otype = "LIMIT" if str(body.order_type).upper() == "LIMIT" else "MARKET"
    target_p = body.target_price if (otype == "LIMIT" and body.target_price is not None) else None

    if mode == "paper" and target_p is not None and payoff["legs"]:
        tot_r = sum(max(1.0, float(l.get("qty") or 1.0)) for l in payoff["legs"])
        cur_net = float(payoff.get("net_credit_unit") or 0.0)
        d_unit = (float(target_p) - cur_net) / tot_r if tot_r > 0 else 0.0
        for l in payoff["legs"]:
            is_buy = l.get("action") == "BUY"
            raw_p = max(0.05, float(l.get("ltp") or 0.0) + (-d_unit if is_buy else d_unit))
            l["ltp"] = round(round(raw_p / 0.05) * 0.05, 2)
        payoff["net_credit_unit"] = round(float(target_p), 2)
        payoff["net_credit_lot"] = round(float(target_p) * payoff["lot_size"] * payoff["lots"], 2)

    from datetime import datetime
    from app.journal import IST

    leg_desc = ", ".join(
        f"{l['action']} {l['qty']}x {l['strike']}{l['option_type']}@{l['ltp']}" for l in payoff["legs"]
    )
    setup_note = (
        f"{payoff['lots']}x lot(s) {prod} | Margin ₹{int(round(payoff['required_margin'])):,} "
        f"| R:R {payoff['risk_reward_text']} | {leg_desc}"
    )

    if mode == "paper":
        from app.positions import _fmt_ist_ts

        pos = paper_positions.open_combination(payoff, product_type=prod, notes=setup_note)
        entry_t = _fmt_ist_ts(pos.opened_at)
        entry = journal.add_trade(
            {
                "date": datetime.now(IST).strftime("%Y-%m-%d"),
                "symbol": f"{idx} {body.strike}",
                "strategy": body.strategy.replace("_", " ").title(),
                "side": "SELL" if payoff["net_credit_lot"] >= 0 else "BUY",
                "qty": payoff["lot_size"] * payoff["lots"],
                "entry_price": abs(payoff["net_credit_unit"]),
                "exit_price": abs(payoff["net_credit_unit"]),
                "pnl": 0.0,
                "notes": f"[PAPER #{pos.id}] {setup_note}",
                "entry_time": entry_t,
                "exit_time": "",
            }
        )
        return {
            "ok": True,
            "mode": "paper",
            "message": "Combination opened under Position → Paper Trade & logged to Journal.",
            "payoff": payoff,
            "position_id": pos.id,
            "journal_id": entry.id,
            "entry_time": entry_t,
        }

    assert trade_hub is not None
    try:
        exec_res = await _execute_fyers_order_with_relay(
            trade_hub,
            "place_combo",
            legs=payoff["legs"],
            product_type=prod,
            order_type=otype,
            target_net_credit=target_p,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    journal_id = None
    combo_id = None
    live_entry_t = datetime.now(IST).strftime("%d %b %I:%M:%S %p")
    if exec_res.get("placed", 0) > 0:
        combo = live_combos.add_combo(
            payoff,
            owner=user.email if user else "admin",
            product_type=prod,
            order_type=otype,
            results=exec_res.get("results", []),
        )
        combo_id = combo["id"]
        from app.positions import _fmt_ist_ts

        live_entry_t = _fmt_ist_ts(combo.get("opened_at") or "") or live_entry_t
        entry = journal.add_trade(
            {
                "date": datetime.now(IST).strftime("%Y-%m-%d"),
                "symbol": f"{idx} {body.strike}",
                "strategy": body.strategy.replace("_", " ").title(),
                "side": "SELL" if payoff["net_credit_lot"] >= 0 else "BUY",
                "qty": payoff["lot_size"] * payoff["lots"],
                "entry_price": abs(payoff["net_credit_unit"]),
                "exit_price": abs(payoff["net_credit_unit"]),
                "pnl": 0.0,
                "notes": f"[FYERS LIVE #{combo_id} {exec_res['placed']}/{exec_res['total']}] {setup_note}",
                "entry_time": live_entry_t,
                "exit_time": "",
            }
        )
        journal_id = entry.id

    return {
        "ok": bool(exec_res.get("ok")),
        "mode": "live",
        "placed": exec_res.get("placed", 0),
        "total": exec_res.get("total", len(payoff["legs"])),
        "results": exec_res.get("results", []),
        "payoff": payoff,
        "combo_id": combo_id,
        "journal_id": journal_id,
        "entry_time": live_entry_t,
    }


@app.get("/api/positions")
async def get_positions(request: Request) -> dict[str, Any]:
    user = _current_session_user(request)
    is_admin = _is_admin_authorized(request)
    quote_hub = _hub_for_user(user)

    open_syms = paper_positions.get_open_symbols()
    live_owner_filter = None if is_admin else (user.email if user else "__none__")
    live_combo_syms = live_combos.get_open_symbols(owner=live_owner_filter) if (is_admin or user) else []
    all_needed_syms = list(dict.fromkeys(open_syms + live_combo_syms))
    live_quotes = await quote_hub.get_watchlist_quotes(all_needed_syms) if all_needed_syms else {}
    paper_data = paper_positions.mark_snapshot(live_quotes)

    broker_hub: DataHub | None = None
    if user and user.has_live_broker():
        broker_hub = _hub_for_user(user)
    elif is_admin:
        broker_hub = hub

    if broker_hub:
        live_data, avail_m = await asyncio.gather(
            asyncio.to_thread(broker_hub.fyers.fetch_live_positions),
            asyncio.to_thread(broker_hub.fyers.fetch_available_margin),
        )
    else:
        live_data = {
            "connected": False,
            "error": (
                "Connect your own FYERS broker in 🔗 My Broker to view live positions."
                if user
                else "Admin / Broker connection required to view live FYERS positions."
            ),
            "positions": [],
            "orders": [],
            "overall": {"total_pnl": 0.0, "realized_pnl": 0.0, "unrealized_pnl": 0.0, "open_count": 0},
        }
        avail_m = None

    active_highlights: list[dict[str, Any]] = [
        {
            "mode": "paper",
            "id": p["id"],
            "index_key": p["index_key"],
            "strategy": p["strategy"],
            "side": p["side"],
            "strike": p["strike"],
            "width": p["width"],
            "ratio": p["ratio"],
            "lots": p["lots"],
            "pnl": p["pnl"],
            "points_pnl": p.get("points_pnl", 0.0),
        }
        for p in paper_data.get("positions", [])
        if p.get("status") == "OPEN"
    ]
    if broker_hub and live_data.get("connected"):
        import os

        prune = os.getenv("STRATDESK_DISABLE_FYERS_NETWORK") != "1" and live_data.get("error") is None
        open_combos = live_combos.sync_with_live_positions(live_data.get("positions", []), prune_closed=prune)
        live_combos_snap = live_combos.mark_snapshot(
            live_quotes,
            live_data.get("positions", []),
            owner=live_owner_filter,
        )
        live_data["combos"] = live_combos_snap.get("combos", [])
        live_data["combos_summary"] = {
            "open_count": live_combos_snap.get("open_count", 0),
            "total_count": live_combos_snap.get("total_count", 0),
            "unrealized_pnl": live_combos_snap.get("unrealized_pnl", 0.0),
            "realized_pnl": live_combos_snap.get("realized_pnl", 0.0),
            "total_pnl": live_combos_snap.get("total_pnl", 0.0),
            "margin_deployed": live_combos_snap.get("margin_deployed", 0.0),
        }
        open_ids = {str(c.get("id") or "") for c in open_combos}
        for lc in live_data["combos"]:
            if lc["id"] in open_ids or lc["status"] == "OPEN":
                active_highlights.append(
                    {
                        "mode": "live",
                        "id": lc["id"],
                        "index_key": lc["index_key"],
                        "strategy": lc["strategy"],
                        "side": lc["side"],
                        "strike": lc["strike"],
                        "width": lc["width"],
                        "ratio": lc["ratio"],
                        "lots": lc["lots"],
                        "pnl": lc["pnl"],
                        "points_pnl": lc.get("points_pnl", 0.0),
                    }
                )
    else:
        live_data["combos"] = []
        live_data["combos_summary"] = {
            "open_count": 0,
            "total_count": 0,
            "unrealized_pnl": 0.0,
            "realized_pnl": 0.0,
            "total_pnl": 0.0,
            "margin_deployed": 0.0,
        }

    return {
        "paper": paper_data,
        "live": live_data,
        "available_margin": round(avail_m, 2) if avail_m is not None else None,
        "active_highlights": active_highlights,
    }


@app.post("/api/positions/paper/{pos_id}/close")
async def close_paper_position(pos_id: str, request: Request) -> dict[str, Any]:
    user = _current_session_user(request)
    is_admin = _is_admin_authorized(request)
    if config.public_view_mode and not (is_admin or user):
        raise HTTPException(status_code=403, detail="Sign in to close paper positions.")

    quote_hub = _hub_for_user(user)
    open_syms = paper_positions.get_open_symbols()
    live_quotes = await quote_hub.get_watchlist_quotes(open_syms) if open_syms else {}
    try:
        closed = paper_positions.close_position(pos_id, live_quotes)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    from datetime import datetime
    from app.journal import IST
    from app.positions import _fmt_ist_ts

    entry_t = _fmt_ist_ts(closed.opened_at)
    exit_t = _fmt_ist_ts(closed.closed_at) or datetime.now(IST).strftime("%d %b %I:%M:%S %p")
    exit_unit = round(
        sum((1.0 if lg.action == "BUY" else -1.0) * lg.qty * lg.exit_ltp for lg in closed.legs),
        2,
    )
    updated_j = journal.update_paper_trade_exit(
        closed.id,
        exit_price=abs(exit_unit),
        exit_time=exit_t,
        pnl=closed.realized_pnl,
        notes=f"[PAPER CLOSED #{closed.id}] Realized ₹{closed.realized_pnl:,.2f}",
    )
    if updated_j is None:
        journal.add_trade(
            {
                "date": datetime.now(IST).strftime("%Y-%m-%d"),
                "symbol": f"{closed.index_key} {closed.strike}",
                "strategy": closed.strategy.replace("_", " ").title(),
                "side": "SELL" if closed.net_credit_lot >= 0 else "BUY",
                "qty": closed.lot_size * closed.lots,
                "entry_price": abs(round(closed.net_credit_lot / max(1, closed.lot_size * closed.lots), 2)),
                "exit_price": abs(exit_unit),
                "pnl": closed.realized_pnl,
                "notes": f"[PAPER CLOSED #{closed.id}] Realized ₹{closed.realized_pnl:,.2f}",
                "entry_time": entry_t,
                "exit_time": exit_t,
            }
        )
    return {
        "ok": True,
        "id": closed.id,
        "realized_pnl": closed.realized_pnl,
        "entry_time": entry_t,
        "exit_time": exit_t,
    }


@app.delete("/api/positions/paper/{pos_id}")
async def delete_paper_position(pos_id: str, request: Request) -> dict[str, Any]:
    user = _current_session_user(request)
    is_admin = _is_admin_authorized(request)
    if config.public_view_mode and not (is_admin or user):
        raise HTTPException(status_code=403, detail="Sign in to delete paper positions.")
    removed = paper_positions.delete_position(pos_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Paper position not found")
    return {"ok": True, "deleted": pos_id}


class LiveExitRequest(BaseModel):
    position_id: str | None = None


@app.post("/api/positions/live/exit")
async def exit_live_position(body: LiveExitRequest, request: Request) -> dict[str, Any]:
    user = _current_session_user(request)
    is_admin = _is_admin_authorized(request)
    broker_hub: DataHub | None = None
    if user and user.has_live_broker():
        broker_hub = _hub_for_user(user)
    elif is_admin:
        broker_hub = hub
    if not broker_hub:
        raise HTTPException(
            status_code=403,
            detail="Connect your own FYERS broker account to square off live positions.",
        )
    try:
        out = await _execute_fyers_order_with_relay(
            broker_hub,
            "exit_position",
            position_id=body.position_id,
        )
        live_combos.clear_by_position_id(body.position_id)
        return out
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/positions/live/combo/{combo_id}/close")
async def close_live_combo(combo_id: str, request: Request) -> dict[str, Any]:
    user = _current_session_user(request)
    is_admin = _is_admin_authorized(request)
    broker_hub: DataHub | None = None
    if user and user.has_live_broker():
        broker_hub = _hub_for_user(user)
    elif is_admin:
        broker_hub = hub
    if not broker_hub:
        raise HTTPException(
            status_code=403,
            detail="Connect your own FYERS broker account to square off live combinations.",
        )
    combo = live_combos.get_combo(combo_id)
    if not combo:
        raise HTTPException(status_code=404, detail=f"Live combination not found: {combo_id}")
    if not is_admin and user and combo.get("owner") != user.email:
        raise HTTPException(status_code=403, detail="Unauthorized live combination access.")
    if str(combo.get("status") or "OPEN") == "CLOSED":
        return {"ok": True, "id": combo_id, "realized_pnl": combo.get("realized_pnl", 0.0)}

    legs = combo.get("legs") or []
    if not legs:
        raise HTTPException(status_code=400, detail="No option legs stored for this combination.")

    syms = [str(lg.get("symbol") or "") for lg in legs if lg.get("symbol")]
    live_quotes = await broker_hub.get_watchlist_quotes(syms) if syms else {}
    live_pos_snap = await asyncio.to_thread(broker_hub.fyers.fetch_live_positions)
    try:
        exit_res = await _execute_fyers_order_with_relay(
            broker_hub,
            "exit_combo",
            legs=legs,
            product_type=str(combo.get("product_type") or "MARGIN"),
            order_type=str(combo.get("order_type") or "MARKET"),
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if exit_res.get("placed", 0) == 0:
        raise HTTPException(status_code=400, detail="FYERS rejected all square-off orders for this combination.")

    closed = live_combos.close_combo(
        combo_id,
        live_quotes=live_quotes,
        live_positions=live_pos_snap.get("positions", []),
    )

    from datetime import datetime
    from app.journal import IST
    from app.positions import _fmt_ist_ts

    entry_t = _fmt_ist_ts(str(closed.get("opened_at") or ""))
    exit_t = _fmt_ist_ts(str(closed.get("closed_at") or "")) or datetime.now(IST).strftime("%d %b %I:%M:%S %p")
    exit_unit = round(
        sum(
            (1.0 if lg.get("action") == "BUY" else -1.0)
            * float(lg.get("qty") or 1)
            * float(lg.get("exit_ltp") or 0.0)
            for lg in (closed.get("legs") or [])
        ),
        2,
    )
    journal.update_live_trade_exit(
        combo_id,
        exit_price=abs(exit_unit),
        exit_time=exit_t,
        pnl=float(closed.get("realized_pnl") or 0.0),
        notes=f"[FYERS LIVE CLOSED #{combo_id}] Realized ₹{float(closed.get('realized_pnl') or 0.0):,.2f}",
    )
    return {
        "ok": bool(exit_res.get("ok")),
        "id": combo_id,
        "placed": exit_res.get("placed", 0),
        "total": exit_res.get("total", len(legs)),
        "results": exit_res.get("results", []),
        "realized_pnl": float(closed.get("realized_pnl") or 0.0),
        "entry_time": entry_t,
        "exit_time": exit_t,
    }


@app.delete("/api/positions/live/combo/{combo_id}")
async def delete_live_combo(combo_id: str, request: Request) -> dict[str, Any]:
    user = _current_session_user(request)
    is_admin = _is_admin_authorized(request)
    if config.public_view_mode and not (is_admin or user):
        raise HTTPException(status_code=403, detail="Sign in to manage live combinations.")
    combo = live_combos.get_combo(combo_id)
    if not combo:
        raise HTTPException(status_code=404, detail="Live combination not found")
    if not is_admin and user and combo.get("owner") != user.email:
        raise HTTPException(status_code=403, detail="Unauthorized")
    live_combos.delete_combo(combo_id)
    return {"ok": True, "deleted": combo_id}


@app.get("/api/optionchain")
async def get_option_chain(
    request: Request,
    symbol: str = Query("NIFTY"),
    expiry: str | None = Query(None),
) -> dict[str, Any]:
    use_hub = _hub_for_request(request)
    snap = await use_hub.get_full_option_chain(symbol, expiry)
    symbols_catalog = [
        {"value": k, "label": f"{k} ({INDICES[k].exchange})", "kind": "INDEX"}
        for k in INDEX_ORDER
    ] + [
        {"value": st["label"], "label": f"{st['label']} (NSE EQ)", "kind": "STOCK"}
        for st in POPULAR_STOCKS
    ]
    return {
        "symbol": snap.index_key,
        "exchange": snap.exchange,
        "source": snap.source,
        "spot": round(snap.spot, 2),
        "change": round(snap.change, 2),
        "change_pct": round(snap.change_pct, 2),
        "atm_strike": snap.atm_strike,
        "atm_straddle": round(snap.atm_straddle, 2),
        "selected_expiry": snap.selected_expiry,
        "expiries": [e.to_dict() for e in snap.expiries],
        "strikes": [s.to_dict() for s in snap.sorted_strikes()],
        "symbols_catalog": symbols_catalog,
        "timestamp": snap.timestamp,
    }


@app.get("/api/tools/analytics")
async def get_tools_analytics(
    request: Request,
    symbol: str = Query("NIFTY"),
    expiry: str | None = Query(None),
    center_strike: int | None = Query(None),
    session_date: str | None = Query(None),
) -> dict[str, Any]:
    use_hub = _hub_for_request(request)
    snap = await use_hub.get_full_option_chain(symbol, expiry)
    fyers_client = use_hub.fyers._client if (use_hub.config.data_source == "fyers" and use_hub.fyers.is_configured) else None
    ohlcv = await fetch_ohlcv(symbol=symbol, interval="5m", fyers_client=fyers_client, live_spot=snap.spot or None)
    payload = compute_tools_payload(
        snap=snap,
        spot_candles=ohlcv.get("candles") or [],
        center_strike=center_strike,
        session_date=session_date,
    )
    payload["symbols_catalog"] = [
        {"value": k, "label": f"{k} ({INDICES[k].exchange})", "kind": "INDEX"}
        for k in INDEX_ORDER
    ] + [
        {"value": st["label"], "label": f"{st['label']} (NSE EQ)", "kind": "STOCK"}
        for st in POPULAR_STOCKS
    ]
    return payload


@app.get("/api/optionchain/download")
async def download_option_chain(
    symbol: str = Query("NIFTY"),
    expiry: str | None = Query(None),
    scope: str = Query("single"),  # single | all_expiries | all_symbols
) -> StreamingResponse:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Symbol",
            "Exchange",
            "Expiry",
            "Spot",
            "CALL_OI",
            "CALL_OI_Chg",
            "CALL_Vol",
            "CALL_IV",
            "CALL_Delta",
            "CALL_Chg",
            "CALL_Bid",
            "CALL_Ask",
            "CALL_LTP",
            "STRIKE",
            "PUT_LTP",
            "PUT_Bid",
            "PUT_Ask",
            "PUT_Chg",
            "PUT_Delta",
            "PUT_IV",
            "PUT_Vol",
            "PUT_OI_Chg",
            "PUT_OI",
            "Straddle",
        ]
    )

    async def _write_snap(sym_name: str, exp_tok: str | None) -> None:
        s = await hub.get_full_option_chain(sym_name, exp_tok)
        for row in s.sorted_strikes():
            writer.writerow(
                [
                    s.index_key,
                    s.exchange,
                    s.selected_expiry,
                    s.spot,
                    row.call_oi,
                    row.call_oich,
                    row.call_volume,
                    row.call_iv,
                    row.call_delta,
                    row.call_chg,
                    row.call_bid,
                    row.call_ask,
                    row.call_ltp,
                    row.strike,
                    row.put_ltp,
                    row.put_bid,
                    row.put_ask,
                    row.put_chg,
                    row.put_delta,
                    row.put_iv,
                    row.put_volume,
                    row.put_oich,
                    row.put_oi,
                    row.straddle,
                ]
            )

    if scope == "all_symbols":
        targets = list(INDEX_ORDER) + [st["label"] for st in POPULAR_STOCKS]
        for sym_t in targets:
            base = await hub.get_full_option_chain(sym_t, None)
            if base.expiries:
                for exp in base.expiries:
                    await _write_snap(sym_t, exp.token)
            else:
                await _write_snap(sym_t, None)
        filename = "all_indices_stocks_all_expiries_option_chain.csv"
    elif scope == "all_expiries":
        base = await hub.get_full_option_chain(symbol, None)
        if base.expiries:
            for exp in base.expiries:
                await _write_snap(symbol, exp.token)
        else:
            await _write_snap(symbol, None)
        filename = f"{symbol.upper()}_all_expiries_option_chain.csv"
    else:
        await _write_snap(symbol, expiry)
        filename = f"{symbol.upper()}_option_chain.csv"

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/screener")
async def get_screener(request: Request) -> dict[str, Any]:
    use_hub = _hub_for_request(request)
    chains = use_hub.get_all_snapshots()
    opps = scan_opportunities(chains)
    return {
        "count": len(opps),
        "opportunities": opps,
        "watchlist": use_hub.watchlist(),
    }


@app.get("/api/config")
async def get_config(request: Request) -> dict[str, Any]:
    return config.masked_dict(include_secrets_meta=_is_admin_authorized(request))


def _sync_token_to_remote(token: str) -> tuple[bool, str]:
    """Push fresh Fyers access + refresh credentials to remote Quantminds site & optional Render env."""
    import httpx

    # Optionally persist refreshed tokens directly into Render Service Environment Variables if configured
    r_key = (config.render_api_key or "").strip()
    r_srv = (config.render_service_id or "").strip()
    if r_key and r_srv and token:
        try:
            headers = {"Authorization": f"Bearer {r_key}", "Accept": "application/json", "Content-Type": "application/json"}
            for env_k, env_v in (
                ("FYERS_ACCESS_TOKEN", token),
                ("FYERS_REFRESH_TOKEN", (config.fyers_refresh_token or "").strip()),
                ("FYERS_PIN", (config.fyers_pin or "").strip()),
            ):
                if env_v:
                    httpx.put(
                        f"https://api.render.com/v1/services/{r_srv}/env-vars/{env_k}",
                        headers=headers,
                        json={"value": env_v},
                        timeout=10.0,
                    )
        except Exception:
            pass

    url = (config.remote_sync_url or "").strip().rstrip("/")
    key = (config.remote_admin_key or "").strip()
    if not url or not key or not token or "localhost" in url or "127.0.0.1" in url:
        return False, ""
    try:
        res = httpx.post(
            f"{url}/api/config/fyers",
            headers={"X-Admin-Key": key},
            json={
                "fyers_app_id": config.fyers_app_id,
                "fyers_secret_id": config.fyers_secret_id,
                "fyers_access_token": token,
                "fyers_refresh_token": config.fyers_refresh_token,
                "fyers_pin": config.fyers_pin,
                "fyers_order_proxy_url": config.fyers_order_proxy_url,
                "data_source": "fyers",
            },
            timeout=12.0,
        )
        if res.status_code == 200:
            try:
                httpx.get(f"{url}/api/state?index=NIFTY", headers={"X-Admin-Key": key}, timeout=12.0)
            except Exception:
                pass
            return True, f"Synced live token to {url}"
        return False, f"Remote sync returned HTTP {res.status_code}"
    except Exception as exc:
        return False, f"Remote sync skipped: {exc}"


def _sync_users_with_remote(url: str, key: str) -> None:
    """Keep durable local allowlist/passwords synchronized with remote ephemeral cloud deployments."""
    import httpx

    try:
        r = httpx.get(f"{url}/api/admin/users/sync", headers={"X-Admin-Key": key}, timeout=8.0)
        if r.status_code != 200:
            return
        remote_list = r.json().get("users") or []
        if not isinstance(remote_list, list):
            return
        remote_by_email = {
            str(u.get("email") or "").strip().lower(): u
            for u in remote_list
            if isinstance(u, dict) and u.get("email")
        }
        # Merge any newer password/user updates made directly on the remote site into local store first
        users.merge_sync_users(remote_list)

        # Push local records back if remote lost passwords, invited users, or fresher state on restart
        needs_push = False
        for email, u in users.users.items():
            rem = remote_by_email.get(email)
            if not rem:
                needs_push = True
                break
            if u.password_hash and rem.get("password_hash") != u.password_hash:
                needs_push = True
                break
            if u.passcode and rem.get("passcode") != u.passcode:
                needs_push = True
                break
            if u.invite_token and rem.get("invite_token") != u.invite_token:
                needs_push = True
                break
            if u.broker_access_token and rem.get("broker_access_token") != u.broker_access_token:
                needs_push = True
                break
        if needs_push:
            httpx.post(
                f"{url}/api/admin/users/sync",
                headers={"X-Admin-Key": key},
                json={"users": users.export_sync_users()},
                timeout=8.0,
            )
    except Exception:
        pass


def _sync_live_combos_with_remote(url: str, key: str) -> None:
    """Keep executed live combination records durable across ephemeral cloud restarts."""
    import httpx

    try:
        r = httpx.get(f"{url}/api/admin/live-combos/sync", headers={"X-Admin-Key": key}, timeout=8.0)
        if r.status_code != 200:
            return
        remote_list = r.json().get("combos") or []
        if not isinstance(remote_list, list):
            return
        live_combos.merge_combos(remote_list)
        local_list = live_combos.export_combos()
        remote_map = {str(c.get("id") or ""): str(c.get("status") or "") for c in remote_list if isinstance(c, dict)}
        needs_push = any(
            str(c.get("id") or "") not in remote_map
            or (str(c.get("status") or "") == "CLOSED" and remote_map.get(str(c.get("id") or "")) == "OPEN")
            for c in local_list
        )
        if needs_push and local_list:
            httpx.post(
                f"{url}/api/admin/live-combos/sync",
                headers={"X-Admin-Key": key},
                json={"combos": local_list},
                timeout=8.0,
            )
    except Exception:
        pass


def _check_and_heal_remote_once() -> bool:
    """Auto-renew expired local Fyers token via refresh_token+PIN and heal remote Quantminds site."""
    import os

    if os.getenv("STRATDESK_DISABLE_FYERS_NETWORK") == "1":
        return False
    if hub.fyers.token_expiry_error() and hub.fyers.can_auto_refresh:
        renewed = hub.fyers.refresh_access_token()
        if renewed:
            _sync_token_to_remote(renewed)
    url = (config.remote_sync_url or "").strip().rstrip("/")
    key = (config.remote_admin_key or "").strip()
    if url and key and "localhost" not in url and "127.0.0.1" not in url:
        _sync_users_with_remote(url, key)
        _sync_live_combos_with_remote(url, key)
    tok = (config.fyers_access_token or "").strip()
    if not url or not key or not tok or "localhost" in url or "127.0.0.1" in url:
        return False
    if hub.fyers.token_expiry_error():
        return False
    try:
        import httpx

        r = httpx.get(f"{url}/api/health", timeout=8.0)
        if r.status_code != 200:
            return False
        h = r.json()
        err_l = str(h.get("last_error") or "").lower()
        needs_sync = (
            bool(h.get("fyers_token_expired"))
            or not bool(h.get("fyers_ready"))
            or "valid token" in err_l
            or "expired" in err_l
            or "missing" in err_l
        )
        if needs_sync:
            ok, _ = _sync_token_to_remote(tok)
            return ok
    except Exception:
        pass
    return False


@app.on_event("startup")
async def _start_remote_sync_watchdog() -> None:
    import os

    if os.getenv("STRATDESK_DISABLE_FYERS_NETWORK") == "1":
        return

    async def _loop() -> None:
        await asyncio.sleep(2.0)
        while True:
            await asyncio.to_thread(_check_and_heal_remote_once)
            await asyncio.sleep(20.0)

    async def _relay_client_loop() -> None:
        url = (config.remote_sync_url or "").strip().rstrip("/")
        key = (config.remote_admin_key or "").strip()
        if not url or not key or "localhost" in url or "127.0.0.1" in url:
            return
        import websockets
        from urllib.parse import quote

        ws_base = url.replace("https://", "wss://", 1).replace("http://", "ws://", 1)
        while True:
            try:
                local_ip = (await asyncio.to_thread(hub.fyers.get_outbound_ip)) or ""
                ws_url = f"{ws_base}/ws/order-relay?admin_key={quote(key)}&relay_ip={quote(local_ip)}"
                async with websockets.connect(ws_url, ping_interval=20, ping_timeout=15) as ws:
                    async for raw in ws:
                        msg = json.loads(raw)
                        rid = msg.get("req_id")
                        act = msg.get("action")
                        pl = msg.get("payload") or {}
                        try:
                            if act == "place_combo":
                                r = await asyncio.to_thread(hub.fyers.place_combination_orders, **pl)
                            elif act == "exit_combo":
                                r = await asyncio.to_thread(hub.fyers.exit_combination_orders, **pl)
                            elif act == "exit_position":
                                r = await asyncio.to_thread(hub.fyers.exit_live_position, **pl)
                            else:
                                raise ValueError(f"Unknown relay action: {act}")
                            await ws.send(json.dumps({"req_id": rid, "ok": True, "result": r}))
                        except Exception as exc:
                            await ws.send(json.dumps({"req_id": rid, "ok": False, "error": str(exc)}))
            except Exception:
                await asyncio.sleep(8.0)

    asyncio.create_task(_loop())
    asyncio.create_task(_relay_client_loop())


@app.get("/api/fyers/outbound-ip")
async def fyers_outbound_ip(request: Request) -> dict[str, Any]:
    _require_admin(request)
    ip = await asyncio.to_thread(hub.fyers.get_outbound_ip)
    return {
        "outbound_ip": ip,
        "order_proxy_set": bool(config.fyers_order_proxy_url),
        "relay_connected": _order_relay.is_connected,
        "relay_ip": _order_relay.relay_ip,
    }


@app.post("/api/config/fyers")
async def save_fyers_config(body: FyersConfigRequest, request: Request) -> dict[str, Any]:
    _require_admin(request)
    if body.fyers_app_id.strip():
        config.fyers_app_id = body.fyers_app_id.strip()
    if body.fyers_secret_id.strip():
        config.fyers_secret_id = body.fyers_secret_id.strip()
    if body.fyers_redirect_uri.strip():
        config.fyers_redirect_uri = body.fyers_redirect_uri.strip()
    if body.fyers_access_token.strip():
        config.fyers_access_token = body.fyers_access_token.strip()
    if body.fyers_refresh_token.strip():
        config.fyers_refresh_token = body.fyers_refresh_token.strip()
    if body.fyers_pin.strip():
        config.fyers_pin = body.fyers_pin.strip()
    if body.fyers_order_proxy_url.strip():
        config.fyers_order_proxy_url = body.fyers_order_proxy_url.strip()
    if body.data_source in ("fyers", "nse", "simulator"):
        config.data_source = body.data_source
    if body.poll_interval_seconds is not None:
        config.poll_interval_seconds = max(0.5, min(30.0, float(body.poll_interval_seconds)))

    config.save()
    hub.update_config(config)
    if body.fyers_access_token.strip() or body.fyers_refresh_token.strip() or body.fyers_pin.strip():
        await asyncio.to_thread(_sync_token_to_remote, config.fyers_access_token)

    profile: dict[str, Any] | None = None
    profile_error: str | None = None
    if hub.fyers.is_configured:
        try:
            profile = await asyncio.to_thread(hub.fyers.test_profile)
        except Exception as exc:
            profile_error = str(exc)

    return {
        "saved": True,
        "config": config.masked_dict(),
        "fyers_ready": hub.fyers.is_configured,
        "profile": profile,
        "profile_error": profile_error,
    }


@app.post("/api/source")
async def switch_source(body: SourceSwitchRequest, request: Request) -> dict[str, Any]:
    _require_admin(request)
    src = body.data_source.lower().strip()
    if src not in ("fyers", "nse", "simulator"):
        raise HTTPException(status_code=400, detail="Invalid data_source")
    if src == "fyers" and not hub.fyers.is_configured:
        raise HTTPException(
            status_code=400,
            detail="Fyers API credentials are not configured yet. Add your App ID & Access Token or complete OAuth login.",
        )
    config.data_source = src
    if body.poll_interval_seconds is not None:
        config.poll_interval_seconds = max(0.5, min(30.0, float(body.poll_interval_seconds)))
    config.save()
    hub.update_config(config)
    return {"data_source": config.data_source, "config": config.masked_dict()}


@app.get("/api/fyers/auth-url")
async def fyers_auth_url(request: Request) -> dict[str, str]:
    _require_admin(request)
    try:
        url = hub.fyers.generate_auth_url()
        return {"auth_url": url}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/fyers/exchange-code")
async def fyers_exchange_code(body: AuthCodeRequest, request: Request) -> dict[str, Any]:
    _require_admin(request)
    raw = body.auth_code_or_url.strip()
    if not raw:
        raise HTTPException(status_code=400, detail="Paste auth_code or the redirected URL.")
    auth_code = raw
    if "auth_code=" in raw:
        from urllib.parse import parse_qs, urlparse

        parsed = urlparse(raw)
        qs = parse_qs(parsed.query)
        if "auth_code" in qs and qs["auth_code"]:
            auth_code = qs["auth_code"][0]
        else:
            # Handle fragment or raw query string
            auth_code = raw.split("auth_code=", 1)[1].split("&", 1)[0]
    try:
        tok = await asyncio.to_thread(hub.fyers.exchange_auth_code, auth_code)
        profile = await asyncio.to_thread(hub.fyers.test_profile)
        remote_synced, remote_msg = await asyncio.to_thread(_sync_token_to_remote, tok)
        return {
            "connected": True,
            "data_source": config.data_source,
            "profile": profile,
            "remote_synced": remote_synced,
            "remote_message": remote_msg,
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/fyers/callback")
async def fyers_callback(
    auth_code: str | None = Query(None),
    s: str | None = Query(None),
    code: int | None = Query(None),
) -> RedirectResponse:
    if not auth_code:
        return RedirectResponse(url="/?fyers_error=missing_auth_code")
    try:
        tok = await asyncio.to_thread(hub.fyers.exchange_auth_code, auth_code)
        remote_synced, _ = await asyncio.to_thread(_sync_token_to_remote, tok)
        suffix = "&remote_synced=1" if remote_synced else ""
        return RedirectResponse(url=f"/?fyers_connected=1{suffix}")
    except Exception as exc:
        from urllib.parse import quote

        return RedirectResponse(url=f"/?fyers_error={quote(str(exc))}")


@app.get("/api/fii-dii")
async def get_fii_dii(refresh: bool = Query(False)) -> dict[str, Any]:
    return await fii_dii.refresh_from_nse(force=refresh)


@app.get("/api/sectors")
async def get_sectors(request: Request) -> dict[str, Any]:
    return await _hub_for_request(request).get_sectors_data()


@app.get("/api/movers")
async def get_index_movers(request: Request, index: str = Query("NIFTY50")) -> dict[str, Any]:
    use_hub = _hub_for_request(request)
    key_u = index.strip().upper()
    if key_u == "NIFTY":
        key_u = "NIFTY50"
    elif key_u == "MIDCAP":
        key_u = "MIDCPNIFTY"
    meta = INDEX_MOVERS_META.get(key_u, INDEX_MOVERS_META["NIFTY50"])
    syms = get_mover_symbols(key_u)
    quotes = await use_hub.get_watchlist_quotes(syms)
    snap_key = meta.get("snapshot_key")
    spot_ov = None
    chg_ov = None
    pct_ov = None
    if snap_key:
        snap = use_hub.get_snapshot(snap_key)
        if snap and snap.spot > 0:
            spot_ov = snap.spot
            chg_ov = snap.change
            pct_ov = snap.change_pct
    return build_index_movers_payload(
        key_u,
        quotes,
        spot_override=spot_ov,
        change_override=chg_ov,
        change_pct_override=pct_ov,
    )


@app.get("/api/order-block")
async def get_order_block(request: Request) -> dict[str, Any]:
    use_hub = _hub_for_request(request)
    quotes = await use_hub.get_watchlist_quotes(FNO_SYMBOLS, subscribe_ws=False)
    payload = compute_order_block_flow(quotes)
    nifty_s = use_hub.get_snapshot("NIFTY")
    bnk_s = use_hub.get_snapshot("BANKNIFTY")
    payload["indices"] = [
        {"label": "NIFTY", "spot": round(nifty_s.spot, 2), "change_pct": round(nifty_s.change_pct, 2)},
        {"label": "BANKNIFTY", "spot": round(bnk_s.spot, 2), "change_pct": round(bnk_s.change_pct, 2)},
    ]
    payload["source"] = use_hub.config.data_source
    return payload


@app.get("/api/order-block/detail")
async def get_order_block_detail(request: Request, symbol: str = Query("NSE:RELIANCE-EQ")) -> dict[str, Any]:
    use_hub = _hub_for_request(request)
    sym_u = normalize_symbol(symbol) or symbol.strip().upper()
    meta = next((x for x in FNO_UNIVERSE if x["symbol"].upper() == sym_u.upper()), None)
    lbl = meta["label"] if meta else infer_label(sym_u)
    sec = meta["sector"] if meta else "F&O"
    quotes = await use_hub.get_watchlist_quotes([sym_u], subscribe_ws=False)
    q = quotes.get(sym_u, {})
    live_spot = float(q.get("ltp") or 0.0) or None
    fyers_client = use_hub.fyers._client if (use_hub.config.data_source == "fyers" and use_hub.fyers.is_configured) else None
    ohlcv = await fetch_ohlcv(symbol=sym_u, interval="5m", fyers_client=fyers_client, live_spot=live_spot)
    return compute_stock_ob_detail(
        symbol=sym_u,
        label=lbl,
        sector=sec,
        candles=ohlcv.get("candles", []),
        quote=q,
    )


@app.get("/api/journal")
async def get_journal(
    from_date: str | None = Query(None),
    to_date: str | None = Query(None),
    year: int | None = Query(None),
    month: int | None = Query(None),
) -> dict[str, Any]:
    return journal.get_summary(from_date=from_date, to_date=to_date, year=year, month=month)


@app.post("/api/journal/trades")
async def add_journal_trade(body: TradeCreateRequest) -> dict[str, Any]:
    try:
        entry = journal.add_trade(body.model_dump())
        return {"created": entry.id, "journal": journal.get_summary()}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/journal/trades/{trade_id}")
async def delete_journal_trade(trade_id: str) -> dict[str, Any]:
    if not journal.delete_trade(trade_id):
        raise HTTPException(status_code=404, detail="Trade not found")
    return {"deleted": trade_id, "journal": journal.get_summary()}


@app.get("/api/chart/ohlcv")
async def get_chart_ohlcv(
    request: Request,
    symbol: str = Query("^GSPC"),
    interval: str = Query("1D"),
) -> dict[str, Any]:
    use_hub = _hub_for_request(request)
    live_spot = None
    sym_u = symbol.strip().upper()
    if sym_u in INDICES:
        live_spot = use_hub.get_snapshot(sym_u).spot
    else:
        q = await use_hub.get_watchlist_quotes([sym_u])
        if sym_u in q:
            live_spot = q[sym_u]["ltp"]
    fyers_client = use_hub.fyers._client if (use_hub.config.data_source == "fyers" and use_hub.fyers.is_configured) else None
    return await fetch_ohlcv(symbol=symbol, interval=interval, fyers_client=fyers_client, live_spot=live_spot)


@app.get("/api/watchlists")
async def list_watchlists(request: Request, slot: int | None = Query(None)) -> dict[str, Any]:
    try:
        return await _build_watchlist_payload(slot, active_hub=_hub_for_request(request))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/watchlists/{slot}/items")
async def add_watchlist_item(request: Request, slot: int, body: WatchlistItemRequest) -> dict[str, Any]:
    try:
        watchlists.add_item(slot, body.symbol, body.label, body.kind)
        return await _build_watchlist_payload(slot, active_hub=_hub_for_request(request))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/watchlists/{slot}/category")
async def add_watchlist_category(request: Request, slot: int, category: str = Query(...)) -> dict[str, Any]:
    try:
        watchlists.add_category(slot, category)
        return await _build_watchlist_payload(slot, active_hub=_hub_for_request(request))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/watchlists/{slot}/items")
async def remove_watchlist_item(request: Request, slot: int, symbol: str = Query(...)) -> dict[str, Any]:
    try:
        watchlists.remove_item(slot, symbol)
        return await _build_watchlist_payload(slot, active_hub=_hub_for_request(request))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.patch("/api/watchlists/{slot}")
async def update_watchlist_slot(request: Request, slot: int, body: WatchlistUpdateRequest) -> dict[str, Any]:
    try:
        if body.name is not None:
            watchlists.rename_slot(slot, body.name)
        if body.activate:
            watchlists.set_active_slot(slot)
        return await _build_watchlist_payload(slot, active_hub=_hub_for_request(request))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.put("/api/watchlists/{slot}/reorder")
async def reorder_watchlist_items(request: Request, slot: int, body: WatchlistReorderRequest) -> dict[str, Any]:
    try:
        watchlists.reorder_items(slot, body.symbols)
        return await _build_watchlist_payload(slot, active_hub=_hub_for_request(request))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.websocket("/ws/order-relay")
async def websocket_order_relay(websocket: WebSocket) -> None:
    ws_key = (
        websocket.query_params.get("admin_key")
        or websocket.headers.get("X-Admin-Key")
        or ""
    ).strip()
    if not config.admin_key or ws_key != config.admin_key:
        await websocket.close(code=4403)
        return
    relay_ip = (websocket.query_params.get("relay_ip") or "").strip()
    await websocket.accept()
    _order_relay.attach(websocket, relay_ip)
    try:
        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)
            _order_relay.resolve(msg)
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        _order_relay.detach(websocket)


@app.websocket("/ws")
async def websocket_stream(websocket: WebSocket) -> None:
    ws_user = users.verify_session_token(websocket.cookies.get(SESSION_COOKIE_NAME))
    if config.require_auth:
        ws_key = (websocket.query_params.get("admin_key") or "").strip()
        key_ok = bool(config.admin_key and ws_key == config.admin_key)
        if not ws_user and not key_ok:
            await websocket.close(code=4401)
            return
    ws_hub = _hub_for_user(ws_user)
    await websocket.accept()
    state: dict[str, Any] = {
        "index": "NIFTY",
        "expiry": None,
        "params": {},
        "wl_slot": watchlists.active_slot,
    }

    async def reader() -> None:
        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)
            if "index" in msg and str(msg["index"]).upper() in INDICES:
                state["index"] = str(msg["index"]).upper()
            if "expiry" in msg:
                state["expiry"] = msg["expiry"]
            if "params" in msg and isinstance(msg["params"], dict):
                state["params"] = msg["params"]
            if "wl_slot" in msg and msg["wl_slot"] in (1, 2, 3, 4, 5):
                state["wl_slot"] = int(msg["wl_slot"])
                watchlists.set_active_slot(state["wl_slot"])
            # Immediate push on user interaction
            await ws_hub.refresh_active(state["index"], state["expiry"])
            await websocket.send_json(
                await _build_payload(
                    state["index"], state["params"], state["wl_slot"], active_hub=ws_hub, user=ws_user
                )
            )

    reader_task = asyncio.create_task(reader())
    try:
        # Send initial snapshot right away
        await ws_hub.refresh_active(state["index"], state["expiry"])
        await websocket.send_json(
            await _build_payload(
                state["index"], state["params"], state["wl_slot"], active_hub=ws_hub, user=ws_user
            )
        )

        while True:
            await asyncio.sleep(config.poll_interval_seconds)
            await ws_hub.refresh_active(state["index"], state["expiry"])
            await websocket.send_json(
                await _build_payload(
                    state["index"], state["params"], state["wl_slot"], active_hub=ws_hub, user=ws_user
                )
            )
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        reader_task.cancel()
