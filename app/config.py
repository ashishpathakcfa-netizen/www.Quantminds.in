"""Configuration, index metadata, and runtime settings persistence."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
SETTINGS_PATH = BASE_DIR / "runtime_settings.json"

load_dotenv(ENV_PATH)


@dataclass(frozen=True)
class IndexSpec:
    key: str
    name: str
    exchange: str
    fyers_symbol: str
    nse_symbol: str
    step: int
    lot_size: int
    default_spot: float
    default_dte: int
    default_iv: float
    ratio_min_w: int
    ratio_max_w: int
    c_bfly_min_w: int
    c_bfly_max_w: int
    bfly_min_w: int
    bfly_max_w: int
    pulse_min_w: int
    pulse_max_w: int


INDICES: dict[str, IndexSpec] = {
    "SENSEX": IndexSpec(
        key="SENSEX",
        name="SENSEX",
        exchange="BSE",
        fyers_symbol="BSE:SENSEX-INDEX",
        nse_symbol="SENSEX",
        step=100,
        lot_size=20,
        default_spot=84525.40,
        default_dte=2,
        default_iv=14.8,
        ratio_min_w=1000,
        ratio_max_w=1500,
        c_bfly_min_w=100,
        c_bfly_max_w=600,
        bfly_min_w=400,
        bfly_max_w=900,
        pulse_min_w=200,
        pulse_max_w=700,
    ),
    "BANKNIFTY": IndexSpec(
        key="BANKNIFTY",
        name="BANKNIFTY",
        exchange="NSE",
        fyers_symbol="NSE:NIFTYBANK-INDEX",
        nse_symbol="BANKNIFTY",
        step=100,
        lot_size=30,
        default_spot=64222.15,
        default_dte=14,
        default_iv=15.4,
        ratio_min_w=1000,
        ratio_max_w=1500,
        c_bfly_min_w=100,
        c_bfly_max_w=600,
        bfly_min_w=400,
        bfly_max_w=900,
        pulse_min_w=200,
        pulse_max_w=700,
    ),
    "FINNIFTY": IndexSpec(
        key="FINNIFTY",
        name="FINNIFTY",
        exchange="NSE",
        fyers_symbol="NSE:FINNIFTY-INDEX",
        nse_symbol="FINNIFTY",
        step=50,
        lot_size=65,
        default_spot=28890.60,
        default_dte=14,
        default_iv=14.2,
        ratio_min_w=500,
        ratio_max_w=750,
        c_bfly_min_w=50,
        c_bfly_max_w=300,
        bfly_min_w=200,
        bfly_max_w=450,
        pulse_min_w=100,
        pulse_max_w=350,
    ),
    "MIDCPNIFTY": IndexSpec(
        key="MIDCPNIFTY",
        name="MIDCPNIFTY",
        exchange="NSE",
        fyers_symbol="NSE:MIDCPNIFTY-INDEX",
        nse_symbol="MIDCPNIFTY",
        step=25,
        lot_size=120,
        default_spot=14511.25,
        default_dte=14,
        default_iv=16.1,
        ratio_min_w=250,
        ratio_max_w=375,
        c_bfly_min_w=25,
        c_bfly_max_w=150,
        bfly_min_w=100,
        bfly_max_w=225,
        pulse_min_w=50,
        pulse_max_w=175,
    ),
    "BANKEX": IndexSpec(
        key="BANKEX",
        name="BANKEX",
        exchange="BSE",
        fyers_symbol="BSE:BANKEX-INDEX",
        nse_symbol="BANKEX",
        step=100,
        lot_size=30,
        default_spot=72280.80,
        default_dte=16,
        default_iv=15.0,
        ratio_min_w=1000,
        ratio_max_w=1500,
        c_bfly_min_w=100,
        c_bfly_max_w=600,
        bfly_min_w=400,
        bfly_max_w=900,
        pulse_min_w=200,
        pulse_max_w=700,
    ),
    "NIFTY": IndexSpec(
        key="NIFTY",
        name="NIFTY",
        exchange="NSE",
        fyers_symbol="NSE:NIFTY50-INDEX",
        nse_symbol="NIFTY",
        step=50,
        lot_size=65,
        default_spot=25936.45,
        default_dte=0,
        default_iv=13.5,
        ratio_min_w=500,
        ratio_max_w=750,
        c_bfly_min_w=50,
        c_bfly_max_w=300,
        bfly_min_w=200,
        bfly_max_w=450,
        pulse_min_w=100,
        pulse_max_w=350,
    ),
}

INDEX_ORDER = ["NIFTY", "SENSEX", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "BANKEX"]


@dataclass
class RuntimeConfig:
    fyers_app_id: str = ""
    fyers_secret_id: str = ""
    fyers_redirect_uri: str = "http://localhost:8050/api/fyers/callback"
    fyers_access_token: str = ""
    fyers_refresh_token: str = ""
    fyers_pin: str = ""
    fyers_order_proxy_url: str = ""
    data_source: str = "fyers"  # "fyers" | "nse" | "simulator"
    poll_interval_seconds: float = 2.5
    public_view_mode: bool = False
    admin_key: str = ""
    require_auth: bool = False
    admin_email: str = ""
    admin_password: str = ""
    auth_secret: str = ""
    site_url: str = "https://www.quantminds.in"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_pass: str = ""
    smtp_from: str = ""
    remote_sync_url: str = ""
    remote_admin_key: str = ""
    render_api_key: str = ""
    render_service_id: str = ""

    @classmethod
    def load(cls) -> "RuntimeConfig":
        pub_raw = os.getenv("PUBLIC_VIEW_MODE", "false").strip().lower()
        req_auth_raw = os.getenv("REQUIRE_AUTH", "false").strip().lower()
        cfg = cls(
            fyers_app_id=os.getenv("FYERS_APP_ID", "").strip(),
            fyers_secret_id=os.getenv("FYERS_SECRET_ID", "").strip(),
            fyers_redirect_uri=os.getenv(
                "FYERS_REDIRECT_URI", "http://localhost:8050/api/fyers/callback"
            ).strip(),
            fyers_access_token=os.getenv("FYERS_ACCESS_TOKEN", "").strip(),
            fyers_refresh_token=os.getenv("FYERS_REFRESH_TOKEN", "").strip(),
            fyers_pin=os.getenv("FYERS_PIN", "").strip(),
            fyers_order_proxy_url=os.getenv("FYERS_ORDER_PROXY_URL", "").strip(),
            data_source=os.getenv("DATA_SOURCE", "fyers").strip().lower(),
            poll_interval_seconds=float(os.getenv("POLL_INTERVAL_SECONDS", "2.5")),
            public_view_mode=pub_raw in ("1", "true", "yes", "on"),
            admin_key=os.getenv("ADMIN_KEY", "").strip(),
            require_auth=req_auth_raw in ("1", "true", "yes", "on"),
            admin_email=os.getenv("ADMIN_EMAIL", "").strip().lower(),
            admin_password=os.getenv("ADMIN_PASSWORD", "").strip(),
            auth_secret=os.getenv("AUTH_SECRET", "").strip(),
            site_url=os.getenv("SITE_URL", "https://www.quantminds.in").strip(),
            smtp_host=os.getenv("SMTP_HOST", "").strip(),
            smtp_port=int(os.getenv("SMTP_PORT", "587") or 587),
            smtp_user=os.getenv("SMTP_USER", "").strip(),
            smtp_pass=os.getenv("SMTP_PASS", "").strip(),
            smtp_from=os.getenv("SMTP_FROM", "").strip(),
            remote_sync_url=os.getenv("REMOTE_SITE_URL", "").strip(),
            remote_admin_key=os.getenv("REMOTE_ADMIN_KEY", "").strip(),
            render_api_key=os.getenv("RENDER_API_KEY", "").strip(),
            render_service_id=os.getenv("RENDER_SERVICE_ID", "").strip(),
        )
        if SETTINGS_PATH.exists():
            try:
                saved: dict[str, Any] = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
                for field_name in (
                    "fyers_app_id",
                    "fyers_secret_id",
                    "fyers_redirect_uri",
                    "fyers_access_token",
                    "fyers_refresh_token",
                    "fyers_pin",
                    "fyers_order_proxy_url",
                    "data_source",
                    "poll_interval_seconds",
                    "require_auth",
                    "admin_email",
                    "site_url",
                    "smtp_host",
                    "smtp_port",
                    "smtp_user",
                    "smtp_pass",
                    "smtp_from",
                ):
                    if field_name in saved and saved[field_name] not in (None, ""):
                        setattr(cfg, field_name, saved[field_name])
            except Exception:
                pass
        if cfg.fyers_access_token and cfg.fyers_app_id:
            cfg.data_source = "fyers"
        return cfg

    def save(self) -> None:
        # Never persist admin_key or auth_secret into runtime_settings.json
        data = {
            "fyers_app_id": self.fyers_app_id,
            "fyers_secret_id": self.fyers_secret_id,
            "fyers_redirect_uri": self.fyers_redirect_uri,
            "fyers_access_token": self.fyers_access_token,
            "fyers_refresh_token": self.fyers_refresh_token,
            "fyers_pin": self.fyers_pin,
            "fyers_order_proxy_url": self.fyers_order_proxy_url,
            "data_source": self.data_source,
            "poll_interval_seconds": self.poll_interval_seconds,
            "require_auth": self.require_auth,
            "admin_email": self.admin_email,
            "site_url": self.site_url,
            "smtp_host": self.smtp_host,
            "smtp_port": self.smtp_port,
            "smtp_user": self.smtp_user,
            "smtp_pass": self.smtp_pass,
            "smtp_from": self.smtp_from,
        }
        SETTINGS_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def masked_dict(self, *, include_secrets_meta: bool = True) -> dict[str, Any]:
        if self.public_view_mode and not include_secrets_meta:
            return {
                "fyers_app_id": "",
                "fyers_secret_id_set": bool(self.fyers_secret_id),
                "fyers_redirect_uri": "",
                "fyers_access_token_set": bool(self.fyers_access_token),
                "fyers_refresh_token_set": bool(self.fyers_refresh_token),
                "fyers_pin_set": bool(self.fyers_pin),
                "fyers_order_proxy_set": bool(self.fyers_order_proxy_url),
                "fyers_token_preview": "",
                "data_source": self.data_source,
                "poll_interval_seconds": self.poll_interval_seconds,
                "public_view_mode": True,
                "require_auth": self.require_auth,
                "site_url": self.site_url,
                "smtp_configured": bool(self.smtp_host and self.smtp_user and self.smtp_pass),
            }
        return {
            "fyers_app_id": self.fyers_app_id,
            "fyers_secret_id_set": bool(self.fyers_secret_id),
            "fyers_redirect_uri": self.fyers_redirect_uri,
            "fyers_access_token_set": bool(self.fyers_access_token),
            "fyers_refresh_token_set": bool(self.fyers_refresh_token),
            "fyers_pin_set": bool(self.fyers_pin),
            "fyers_order_proxy_set": bool(self.fyers_order_proxy_url),
            "fyers_token_preview": (
                f"{self.fyers_access_token[:6]}...{self.fyers_access_token[-4:]}"
                if len(self.fyers_access_token) > 12
                else ("SET" if self.fyers_access_token else "")
            ),
            "data_source": self.data_source,
            "poll_interval_seconds": self.poll_interval_seconds,
            "public_view_mode": self.public_view_mode,
            "require_auth": self.require_auth,
            "site_url": self.site_url,
            "smtp_configured": bool(self.smtp_host and self.smtp_user and self.smtp_pass),
        }
