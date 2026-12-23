"""Tests for email-based user access control, invite links, OTP verification, and session cookies."""

from __future__ import annotations

import os

os.environ["STRATDESK_DISABLE_FYERS_NETWORK"] = "1"

from fastapi.testclient import TestClient

import app.main as main_mod
from app.config import RuntimeConfig
from app.data_hub import DataHub
from app.users import UserAccessStore


def _setup_auth_app(monkeypatch, tmp_path):
    cfg = RuntimeConfig(
        data_source="simulator",
        public_view_mode=True,
        require_auth=True,
        admin_email="owner@quantminds.in",
        admin_key="secret-admin-key",
        auth_secret="test-signing-secret-xyz",
        site_url="https://www.quantminds.in",
    )
    store = UserAccessStore(path=tmp_path / "allowed_users.json", secret_override=cfg.auth_secret)
    store.ensure_admin_email(cfg.admin_email)
    hub = DataHub(cfg)
    monkeypatch.setattr(main_mod, "config", cfg)
    monkeypatch.setattr(main_mod, "hub", hub)
    monkeypatch.setattr(main_mod, "users", store)
    return cfg, store


def test_email_access_gate_invite_and_revoke(monkeypatch, tmp_path):
    _cfg, _store = _setup_auth_app(monkeypatch, tmp_path)
    client = TestClient(main_mod.app)

    # 1. Public login & health endpoints work without session
    assert client.get("/api/health").status_code == 200
    login_pg = client.get("/login")
    assert login_pg.status_code == 200
    assert "Quant" in login_pg.text and "minds" in login_pg.text
    for expected in (
        "Options Analytics",
        "Strategy Live Excel",
        "Money Flow Data",
        "Index Movers",
        "Save Password &amp; Enter Quantminds",
        "Change Password",
        "FYERS",
        "Zerodha",
        "Dhan",
        "Arrow",
        "Alice Blue",
        "Arihant",
    ):
        assert expected in login_pg.text
    assert "sendCodeBtn" not in login_pg.text

    # 2. Protected HTML & API endpoints reject unauthenticated visitors
    home_anon = client.get("/", follow_redirects=False)
    assert home_anon.status_code == 302
    assert home_anon.headers["location"].startswith("/login")
    assert client.get("/api/state?index=NIFTY").status_code == 401

    # 3. Unknown email cannot log in
    r_bad = client.post("/api/auth/request-code", json={"email": "stranger@gmail.com"})
    assert r_bad.status_code == 403

    # 4. Admin adds a member email and retrieves invite link + 6-digit code
    r_add = client.post(
        "/api/admin/users",
        headers={"X-Admin-Key": "secret-admin-key"},
        json={"email": "Trader@Gmail.com", "name": "Trader One", "role": "member"},
    )
    assert r_add.status_code == 200
    user_info = r_add.json()["user"]
    assert user_info["email"] == "trader@gmail.com"
    assert user_info["invite_url"].startswith("https://www.quantminds.in/login?invite=")
    assert len(user_info["passcode"]) == 6

    # 5. Member signs in using their 6-digit code (on a fresh client) and can change their password
    member_client = TestClient(main_mod.app)
    r_login = member_client.post(
        "/api/auth/verify",
        json={"email": "trader@gmail.com", "code": user_info["passcode"]},
    )
    assert r_login.status_code == 200
    assert r_login.json()["user"]["role"] == "member"
    assert r_login.json()["user"]["has_password"] is False

    r_set_pw = member_client.post("/api/auth/set-password", json={"password": "TraderNewPassword1"})
    assert r_set_pw.status_code == 200
    member_pw_relogin = TestClient(main_mod.app)
    assert member_pw_relogin.post(
        "/api/auth/verify",
        json={"email": "trader@gmail.com", "password": "TraderNewPassword1"},
    ).status_code == 200

    # 6. Authenticated member can open live sheets, chart, and state API
    assert member_client.get("/").status_code == 200
    assert member_client.get("/chart?symbol=NSE:RELIANCE-EQ").status_code == 200
    assert member_client.get("/api/state?index=NIFTY").status_code == 200

    # 7. Member is blocked from admin endpoints (user manager & Fyers keys)
    assert member_client.get("/api/admin/users").status_code == 403
    assert member_client.post("/api/source", json={"data_source": "simulator"}).status_code == 403

    # 8. Admin signs in with invite token and revokes the member; member is kicked immediately
    admin_client = TestClient(main_mod.app)
    r_adm_list = admin_client.get(
        "/api/admin/users", headers={"X-Admin-Key": "secret-admin-key"}
    ).json()
    admin_u = next(u for u in r_adm_list["users"] if u["email"] == "owner@quantminds.in")
    r_adm_login = admin_client.post(
        "/api/auth/verify", json={"invite_token": admin_u["invite_token"]}
    )
    assert r_adm_login.status_code == 200
    assert admin_client.get("/api/admin/users").status_code == 200

    r_rev = admin_client.patch(
        "/api/admin/users",
        json={"email": "trader@gmail.com", "active": False},
    )
    assert r_rev.status_code == 200
    assert member_client.get("/api/state?index=NIFTY").status_code == 401

    # 9. Admin can bootstrap session seamlessly via /?admin_key=... including WebSocket
    key_client = TestClient(main_mod.app)
    r_boot = key_client.get("/?admin_key=secret-admin-key")
    assert r_boot.status_code == 200
    assert key_client.get("/api/admin/users").status_code == 200
    with key_client.websocket_connect("/ws") as ws:
        ws_msg = ws.receive_json()
        assert ws_msg["active_index"] == "NIFTY"

    # 10. Email + Password login and per-user Broker API routing
    r_pw_add = admin_client.post(
        "/api/admin/users",
        json={"email": "apiuser@gmail.com", "name": "API User", "password": "MySecret99", "role": "member"},
    )
    assert r_pw_add.status_code == 200
    assert r_pw_add.json()["user"]["has_password"] is True

    pw_client = TestClient(main_mod.app)
    assert pw_client.post("/api/auth/verify", json={"email": "apiuser@gmail.com", "password": "Wrong"}).status_code == 403
    assert pw_client.post("/api/auth/verify", json={"email": "apiuser@gmail.com", "password": "MySecret99"}).status_code == 200

    r_br = pw_client.post(
        "/api/user/broker",
        json={
            "broker": "fyers",
            "app_id": "USERAPP123-100",
            "secret_id": "usersecret",
            "access_token": "user_tok_999999999999",
        },
    )
    assert r_br.status_code == 200
    assert r_br.json()["live_feed_active"] is True
    assert pw_client.get("/api/user/broker").json()["broker"]["app_id_masked"].startswith("USER")

    r_clr = pw_client.post("/api/user/broker", json={"clear": True})
    assert r_clr.status_code == 200
    assert r_clr.json()["live_feed_active"] is False

    # 11. Direct Change Password on /login using 6-digit code -> new password works cleanly
    chg_add = admin_client.post("/api/admin/users", json={"email": "otpuser@gmail.com", "role": "member"}).json()
    otp_code = chg_add["user"]["passcode"]
    chg_client = TestClient(main_mod.app)
    r_chg = chg_client.post(
        "/api/auth/change-password",
        json={"email": "otpuser@gmail.com", "current_secret": otp_code, "new_password": "BrandNewPassword"},
    )
    assert r_chg.status_code == 200
    assert r_chg.json()["user"]["has_password"] is True
    assert chg_client.get("/api/state?index=NIFTY").status_code == 200
    relogin = TestClient(main_mod.app)
    assert relogin.post(
        "/api/auth/verify",
        json={"email": "otpuser@gmail.com", "password": "BrandNewPassword"},
    ).status_code == 200


def test_permanent_auto_login_deterministic_and_sync(monkeypatch, tmp_path):
    cfg, store = _setup_auth_app(monkeypatch, tmp_path)
    adm1 = store.get_user("owner@quantminds.in")
    assert adm1 is not None

    # 1. Fresh store on a restarted host with same secret_override produces identical passcode & invite token
    fresh_store = UserAccessStore(path=tmp_path / "fresh_allowed_users.json", secret_override=cfg.auth_secret)
    adm2 = fresh_store.ensure_admin_email(cfg.admin_email)
    assert adm2 is not None
    assert adm2.passcode == adm1.passcode
    assert adm2.invite_token == adm1.invite_token

    # 2. Quantminds apex/www cookie sharing + remember_token auto-login + logout revocation
    client = TestClient(main_mod.app, base_url="https://quantminds.in")
    r_login = client.post(
        "/api/auth/verify",
        json={"invite_token": adm1.invite_token, "remember": True},
    )
    assert r_login.status_code == 200
    remember_tok = r_login.json()["remember_token"]
    assert remember_tok
    set_cookie_hdr = r_login.headers.get("set-cookie", "")
    assert "Domain=.quantminds.in" in set_cookie_hdr
    assert f"Max-Age={400 * 24 * 3600}" in set_cookie_hdr

    # Sliding cookie renewal across apex -> www.quantminds.in
    r_sess = client.get("https://www.quantminds.in/api/auth/session")
    assert r_sess.status_code == 200
    assert r_sess.json()["authenticated"] is True
    assert "Domain=.quantminds.in" in r_sess.headers.get("set-cookie", "")

    # Auto-login from a clean client using stored remember_token
    auto_client = TestClient(main_mod.app, base_url="https://www.quantminds.in")
    r_auto = auto_client.post(
        "/api/auth/verify",
        json={"remember_token": remember_tok},
    )
    assert r_auto.status_code == 200
    assert r_auto.json()["user"]["email"] == "owner@quantminds.in"

    # Explicit logout clears cookie on .quantminds.in
    r_out = client.post("https://www.quantminds.in/api/auth/logout")
    assert r_out.status_code == 200
    assert client.get("https://www.quantminds.in/api/auth/session").json()["authenticated"] is False

    # Re-auth client for sync export test
    client.post("/api/auth/verify", json={"invite_token": adm1.invite_token, "remember": True})

    # 3. Sync export & merge restores saved passwords and extra members across restarts
    client.post("/api/auth/set-password", json={"password": "PermanentOwnerPass99"})
    client.post(
        "/api/admin/users",
        headers={"X-Admin-Key": "secret-admin-key"},
        json={"email": "member.sync@gmail.com", "role": "member", "password": "MemberPass88"},
    )
    exported = client.get("/api/admin/users/sync", headers={"X-Admin-Key": "secret-admin-key"}).json()["users"]

    # Simulate wiped remote instance
    monkeypatch.setattr(main_mod, "users", fresh_store)
    r_sync = client.post(
        "/api/admin/users/sync",
        headers={"X-Admin-Key": "secret-admin-key"},
        json={"users": exported},
    )
    assert r_sync.status_code == 200
    assert fresh_store.verify_credentials(raw_email="owner@quantminds.in", password="PermanentOwnerPass99").email == "owner@quantminds.in"
    assert fresh_store.verify_credentials(raw_email="member.sync@gmail.com", password="MemberPass88").email == "member.sync@gmail.com"
