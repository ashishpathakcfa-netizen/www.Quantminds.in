"""Tests guaranteeing strict Fyers-only mode, WebSocket tick overlay, and chain caching."""

from __future__ import annotations

import os
from datetime import datetime

os.environ["STRATDESK_DISABLE_FYERS_NETWORK"] = "1"

import pytest

from app.config import RuntimeConfig
from app.data_hub import DataHub
from app.providers.fyers_provider import FyersProvider


def test_fyers_mode_never_falls_back_to_simulator(monkeypatch, tmp_path):
    import app.providers.fyers_provider as fp_mod

    monkeypatch.setattr(fp_mod, "LAST_CHAINS_PATH", tmp_path / "nonexistent_chains.json")
    monkeypatch.setattr(fp_mod, "MASTER_CACHE_PATH", tmp_path / "nonexistent_master.json")
    cfg = RuntimeConfig(
        fyers_app_id="MWTNB9IQ2Q-200",
        fyers_secret_id="secret",
        fyers_access_token="tok_dummy",
        data_source="fyers",
    )
    hub = DataHub(cfg)

    def _boom(*args, **kwargs):
        raise RuntimeError("Fyers quota exceeded (-360)")

    monkeypatch.setattr(hub.fyers, "fetch_chain", _boom)

    import asyncio

    snap = asyncio.run(hub.refresh_active("NIFTY"))
    assert snap.source == "fyers"
    assert snap.spot == 0.0
    assert snap.strikes == {}
    assert "Fyers quota exceeded" in (snap.error or "")

    # Watchlist quotes for NSE/BSE symbols must NOT synthesize simulator quotes on failure
    monkeypatch.setattr(hub.fyers, "fetch_quotes", _boom)
    wl_q = asyncio.run(hub.get_watchlist_quotes(["NSE:RELIANCE-EQ", "NSE:NIFTY50-INDEX"]))
    assert wl_q == {}


def test_fyers_ws_ticks_overlay_live_prices_and_straddles():
    cfg = RuntimeConfig(
        fyers_app_id="MWTNB9IQ2Q-200",
        fyers_secret_id="secret",
        fyers_access_token="tok_dummy",
        data_source="fyers",
    )
    fp = FyersProvider(cfg)
    fp._master_by_under = {
        "NIFTY": {
            "lot": 65,
            "expiries": {
                "1797328800": {"token": "1797328800", "disp": "15 Dec 2026", "flag": "W"},
            },
            "strikes": {
                "1797328800": {
                    "25950": {"CE": "NSE:NIFTY26D1525950CE", "PE": "NSE:NIFTY26D1525950PE"},
                    "26000": {"CE": "NSE:NIFTY26D1526000CE", "PE": "NSE:NIFTY26D1526000PE"},
                    "26050": {"CE": "NSE:NIFTY26D1526050CE", "PE": "NSE:NIFTY26D1526050PE"},
                }
            },
        }
    }

    fp._handle_ws_message(
        [
            {"symbol": "NSE:NIFTY50-INDEX", "ltp": 26012.40, "prev_close_price": 25900.0},
            {"symbol": "NSE:INDIAVIX-INDEX", "ltp": 13.85, "prev_close_price": 14.10},
            {"symbol": "NSE:NIFTY26D1526000CE", "ltp": 48.50, "prev_close_price": 40.0},
            {"symbol": "NSE:NIFTY26D1526000PE", "ltp": 36.25, "prev_close_price": 45.0},
        ]
    )

    snap = fp._build_master_ws_snapshot("NIFTY", "1797328800")
    assert snap is not None
    assert snap.source == "fyers"
    assert snap.spot == 26012.40
    assert snap.vix == 13.85
    assert snap.atm_strike == 26000
    assert snap.strikes[26000].call_ltp == 48.50
    assert snap.strikes[26000].put_ltp == 36.25
    assert snap.current_straddle == 84.75
    assert snap.lot_size == 65


def test_public_view_mode_protects_admin_routes(monkeypatch):
    from fastapi.testclient import TestClient
    import app.main as main_mod

    pub_cfg = RuntimeConfig(
        fyers_app_id="MWTNB9IQ2Q-200",
        fyers_secret_id="secret",
        fyers_access_token="tok_secret_1234567890",
        data_source="simulator",
        public_view_mode=True,
        admin_key="top-secret-admin",
    )
    pub_hub = DataHub(pub_cfg)
    monkeypatch.setattr(main_mod, "config", pub_cfg)
    monkeypatch.setattr(main_mod, "hub", pub_hub)

    client = TestClient(main_mod.app)
    cfg_pub = client.get("/api/config").json()
    assert cfg_pub["public_view_mode"] is True
    assert cfg_pub["fyers_app_id"] == ""
    assert cfg_pub["fyers_token_preview"] == ""

    r_src = client.post("/api/source", json={"data_source": "simulator"})
    assert r_src.status_code == 403

    r_auth = client.post(
        "/api/source",
        headers={"X-Admin-Key": "top-secret-admin"},
        json={"data_source": "simulator"},
    )
    assert r_auth.status_code == 200


def test_expired_fyers_jwt_detected_cleanly():
    import base64
    import json

    header = base64.urlsafe_b64encode(b'{"alg":"HS256"}').rstrip(b"=").decode("ascii")
    past_payload = base64.urlsafe_b64encode(json.dumps({"exp": 1700000000}).encode()).rstrip(b"=").decode("ascii")
    expired_jwt = f"{header}.{past_payload}.sig"
    cfg = RuntimeConfig(
        fyers_app_id="MWTNB9IQ2Q-200",
        fyers_secret_id="secret",
        fyers_access_token=expired_jwt,
        data_source="fyers",
    )
    fp = FyersProvider(cfg)
    msg = fp.token_expiry_error()
    assert msg is not None and "expired" in msg.lower()
    with pytest.raises(RuntimeError, match="expired"):
        fp.fetch_chain("NIFTY")


def test_fyers_refresh_token_auto_renewal(monkeypatch):
    import base64
    import json
    import app.providers.fyers_provider as fp_mod

    header = base64.urlsafe_b64encode(b'{"alg":"HS256"}').rstrip(b"=").decode("ascii")
    past_payload = base64.urlsafe_b64encode(json.dumps({"exp": 1700000000}).encode()).rstrip(b"=").decode("ascii")
    future_payload = base64.urlsafe_b64encode(json.dumps({"exp": 2500000000}).encode()).rstrip(b"=").decode("ascii")
    expired_jwt = f"{header}.{past_payload}.sig"
    fresh_jwt = f"{header}.{future_payload}.sig"

    cfg = RuntimeConfig(
        fyers_app_id="MWTNB9IQ2Q-200",
        fyers_secret_id="secret",
        fyers_access_token=expired_jwt,
        fyers_refresh_token="ref_tok_old",
        fyers_pin="1234",
        data_source="fyers",
    )
    monkeypatch.setattr(cfg, "save", lambda: None)
    fp = FyersProvider(cfg)
    assert fp.can_auto_refresh is True

    monkeypatch.delenv("STRATDESK_DISABLE_FYERS_NETWORK", raising=False)
    monkeypatch.setattr(fp, "start_stream", lambda: None)
    monkeypatch.setattr(fp, "stop_stream", lambda: None)

    class _FakeRes:
        status_code = 200

        def json(self):
            return {"s": "ok", "access_token": fresh_jwt, "refresh_token": "ref_tok_new"}

    captured = {}

    def _fake_post(url, json=None, timeout=12.0):
        captured["url"] = url
        captured["json"] = json
        return _FakeRes()

    monkeypatch.setattr(fp_mod.httpx, "post", _fake_post)
    out_tok = fp.refresh_access_token()
    monkeypatch.setenv("STRATDESK_DISABLE_FYERS_NETWORK", "1")

    assert out_tok == fresh_jwt
    assert cfg.fyers_access_token == fresh_jwt
    assert cfg.fyers_refresh_token == "ref_tok_new"
    assert fp.token_expiry_error() is None
    assert captured["json"]["grant_type"] == "refresh_token"
    assert captured["json"]["pin"] == "1234"
    from app.providers.fyers_provider import _IPv4HTTPAdapter

    assert isinstance(fp._client.service.session.get_adapter("https://api-t1.fyers.in"), _IPv4HTTPAdapter)
