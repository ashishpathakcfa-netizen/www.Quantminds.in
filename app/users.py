"""Email-based user access allowlist, OTP / invite links, and signed session cookies for Quantminds.in."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import smtplib
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any

from app.config import BASE_DIR

USERS_PATH = BASE_DIR / "allowed_users.json"
SESSION_COOKIE_NAME = "qm_session"
SESSION_TTL_SECONDS = 400 * 24 * 3600  # 400 days (browser max), auto-renewed on visits
REMEMBER_TTL_SECONDS = 10 * 365 * 24 * 3600  # 10 years device remember-me token
OTP_TTL_SECONDS = 15 * 60

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def normalize_email(raw: str) -> str:
    return (raw or "").strip().lower()


def validate_email(raw: str) -> str:
    email = normalize_email(raw)
    if not _EMAIL_RE.match(email):
        raise ValueError(f"Invalid email address: {raw!r}")
    return email


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def _gen_passcode() -> str:
    return f"{secrets.randbelow(900000) + 100000}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash_password(password: str) -> str:
    pw = (password or "").strip()
    if not pw:
        return ""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode("ascii"), 120_000).hex()
    return f"{salt}${digest}"


def _verify_password(password: str, stored: str) -> bool:
    pw = (password or "").strip()
    if not pw or not stored or "$" not in stored:
        return False
    salt, expected = stored.split("$", 1)
    got = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode("ascii"), 120_000).hex()
    return secrets.compare_digest(got, expected)


SUPPORTED_BROKERS = ("fyers", "zerodha", "dhan", "aliceblue", "arrow", "arihant")


@dataclass
class AllowedUser:
    email: str
    name: str = ""
    role: str = "member"  # "admin" | "member"
    active: bool = True
    passcode: str = ""
    password_hash: str = ""
    invite_token: str = ""
    created_at: str = ""
    last_login_at: str = ""
    otp_code: str = ""
    otp_expires_at: float = 0.0
    broker: str = ""
    broker_app_id: str = ""
    broker_secret_id: str = ""
    broker_access_token: str = ""
    broker_redirect_uri: str = ""

    def has_live_broker(self) -> bool:
        return bool(self.broker == "fyers" and self.broker_app_id and self.broker_access_token)

    def broker_summary(self) -> dict[str, Any]:
        app_id = self.broker_app_id or ""
        masked_id = f"{app_id[:4]}***{app_id[-3:]}" if len(app_id) > 7 else ("SET" if app_id else "")
        return {
            "broker": self.broker,
            "configured": bool(self.broker and (self.broker_app_id or self.broker_access_token)),
            "live_feed_active": self.has_live_broker(),
            "app_id_masked": masked_id,
            "has_token": bool(self.broker_access_token),
            "redirect_uri": self.broker_redirect_uri,
        }

    def public_dict(self, site_url: str = "") -> dict[str, Any]:
        base = (site_url or "").rstrip("/")
        invite_path = f"/login?invite={self.invite_token}"
        return {
            "email": self.email,
            "name": self.name or self.email.split("@", 1)[0],
            "role": self.role,
            "active": self.active,
            "passcode": self.passcode,
            "has_password": bool(self.password_hash),
            "broker": self.broker,
            "broker_live": self.has_live_broker(),
            "invite_token": self.invite_token,
            "invite_url": f"{base}{invite_path}" if base else invite_path,
            "created_at": self.created_at,
            "last_login_at": self.last_login_at,
        }


class UserAccessStore:
    """Persistent email allowlist and HMAC-signed session manager."""

    def __init__(self, path: Path = USERS_PATH, secret_override: str = "") -> None:
        self._path = path
        self._secret_override = secret_override.strip()
        self.signing_secret: str = ""
        self.users: dict[str, AllowedUser] = {}
        self._load()

    def _effective_secret(self) -> str:
        return self._secret_override or self.signing_secret

    def _default_passcode(self, email: str) -> str:
        secret = self._effective_secret()
        if not secret:
            return _gen_passcode()
        digest = hmac.new(
            secret.encode("utf-8"),
            f"passcode:{normalize_email(email)}".encode("utf-8"),
            hashlib.sha256,
        ).digest()
        val = int.from_bytes(digest[:4], "big") % 900000 + 100000
        return f"{val}"

    def _default_invite_token(self, email: str) -> str:
        secret = self._effective_secret()
        if not secret:
            return secrets.token_urlsafe(24)
        digest = hmac.new(
            secret.encode("utf-8"),
            f"invite:{normalize_email(email)}".encode("utf-8"),
            hashlib.sha256,
        ).digest()
        return _b64u_encode(digest[:24])

    def set_secret_override(self, secret: str) -> None:
        if secret and secret.strip():
            self._secret_override = secret.strip()

    def _load(self) -> None:
        if self._path.exists():
            try:
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                self.signing_secret = str(raw.get("signing_secret") or "")
                for u in raw.get("users", []):
                    email = normalize_email(str(u.get("email") or ""))
                    if not email:
                        continue
                    self.users[email] = AllowedUser(
                        email=email,
                        name=str(u.get("name") or ""),
                        role="admin" if u.get("role") == "admin" else "member",
                        active=bool(u.get("active", True)),
                        passcode=str(u.get("passcode") or _gen_passcode()),
                        password_hash=str(u.get("password_hash") or ""),
                        invite_token=str(u.get("invite_token") or secrets.token_urlsafe(24)),
                        created_at=str(u.get("created_at") or _now_iso()),
                        last_login_at=str(u.get("last_login_at") or ""),
                        otp_code=str(u.get("otp_code") or ""),
                        otp_expires_at=float(u.get("otp_expires_at") or 0.0),
                        broker=str(u.get("broker") or ""),
                        broker_app_id=str(u.get("broker_app_id") or ""),
                        broker_secret_id=str(u.get("broker_secret_id") or ""),
                        broker_access_token=str(u.get("broker_access_token") or ""),
                        broker_redirect_uri=str(u.get("broker_redirect_uri") or ""),
                    )
            except Exception:
                self.users = {}
        if not self.signing_secret:
            self.signing_secret = secrets.token_hex(32)
            self._save()

    def _save(self) -> None:
        payload = {
            "signing_secret": self.signing_secret,
            "users": [asdict(u) for u in self.users.values()],
        }
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def ensure_admin_email(self, raw_email: str, password: str = "") -> AllowedUser | None:
        email = normalize_email(raw_email)
        if not email or not _EMAIL_RE.match(email):
            return None
        existing = self.users.get(email)
        if existing:
            changed = False
            if existing.role != "admin":
                existing.role = "admin"
                changed = True
            if not existing.active:
                existing.active = True
                changed = True
            if password.strip() and not _verify_password(password, existing.password_hash):
                existing.password_hash = _hash_password(password)
                changed = True
            if changed:
                self._save()
            return existing
        user = AllowedUser(
            email=email,
            name="Admin",
            role="admin",
            active=True,
            passcode=self._default_passcode(email),
            password_hash=_hash_password(password) if password.strip() else "",
            invite_token=self._default_invite_token(email),
            created_at=_now_iso(),
        )
        self.users[email] = user
        self._save()
        return user

    def has_active_admin(self) -> bool:
        return any(u.active and u.role == "admin" for u in self.users.values())

    def get_user(self, raw_email: str) -> AllowedUser | None:
        return self.users.get(normalize_email(raw_email))

    def get_by_invite(self, token: str) -> AllowedUser | None:
        tok = (token or "").strip()
        if not tok:
            return None
        for u in self.users.values():
            if u.invite_token and secrets.compare_digest(u.invite_token, tok):
                return u
        return None

    def upsert_user(
        self,
        raw_email: str,
        name: str = "",
        role: str = "member",
        active: bool = True,
        password: str = "",
    ) -> AllowedUser:
        email = validate_email(raw_email)
        clean_role = "admin" if str(role).strip().lower() == "admin" else "member"
        existing = self.users.get(email)
        if existing:
            if name.strip():
                existing.name = name.strip()[:60]
            existing.role = clean_role
            existing.active = bool(active)
            if password.strip():
                existing.password_hash = _hash_password(password)
            if not existing.passcode:
                existing.passcode = _gen_passcode()
            if not existing.invite_token:
                existing.invite_token = secrets.token_urlsafe(24)
            self._save()
            return existing

        user = AllowedUser(
            email=email,
            name=name.strip()[:60] if name else email.split("@", 1)[0],
            role=clean_role,
            active=bool(active),
            passcode=self._default_passcode(email),
            password_hash=_hash_password(password) if password.strip() else "",
            invite_token=self._default_invite_token(email),
            created_at=_now_iso(),
        )
        self.users[email] = user
        self._save()
        return user

    def update_user(
        self,
        raw_email: str,
        *,
        active: bool | None = None,
        role: str | None = None,
        name: str | None = None,
        password: str | None = None,
        regenerate_code: bool = False,
    ) -> AllowedUser:
        email = validate_email(raw_email)
        user = self.users.get(email)
        if not user:
            raise KeyError(f"User not found: {email}")
        if active is not None:
            user.active = bool(active)
        if role is not None:
            user.role = "admin" if str(role).strip().lower() == "admin" else "member"
        if name is not None and name.strip():
            user.name = name.strip()[:60]
        if password is not None and password.strip():
            user.password_hash = _hash_password(password)
        if regenerate_code:
            user.passcode = _gen_passcode()
            user.invite_token = secrets.token_urlsafe(24)
        self._save()
        return user

    def set_user_broker(
        self,
        raw_email: str,
        *,
        broker: str,
        app_id: str = "",
        secret_id: str = "",
        access_token: str = "",
        redirect_uri: str = "",
        clear: bool = False,
    ) -> AllowedUser:
        email = validate_email(raw_email)
        user = self.users.get(email)
        if not user:
            raise KeyError(f"User not found: {email}")
        if clear:
            user.broker = ""
            user.broker_app_id = ""
            user.broker_secret_id = ""
            user.broker_access_token = ""
            user.broker_redirect_uri = ""
            self._save()
            return user
        b_key = (broker or "").strip().lower()
        if b_key not in SUPPORTED_BROKERS:
            raise ValueError(f"Unsupported broker: {broker}")
        if user.broker != b_key:
            user.broker_app_id = ""
            user.broker_secret_id = ""
            user.broker_access_token = ""
            user.broker_redirect_uri = ""
        user.broker = b_key
        if app_id.strip():
            user.broker_app_id = app_id.strip()
        if secret_id.strip():
            user.broker_secret_id = secret_id.strip()
        if access_token.strip():
            user.broker_access_token = access_token.strip()
        if redirect_uri.strip():
            user.broker_redirect_uri = redirect_uri.strip()
        self._save()
        return user

    def delete_user(self, raw_email: str) -> bool:
        email = normalize_email(raw_email)
        if email in self.users:
            del self.users[email]
            self._save()
            return True
        return False

    def list_users(self, site_url: str = "") -> list[dict[str, Any]]:
        ordered = sorted(
            self.users.values(),
            key=lambda u: (0 if u.role == "admin" else 1, u.email),
        )
        return [u.public_dict(site_url=site_url) for u in ordered]

    def issue_otp(self, raw_email: str) -> tuple[AllowedUser, str]:
        email = validate_email(raw_email)
        user = self.users.get(email)
        if not user or not user.active:
            raise PermissionError(f"{email} is not authorized to access Quantminds.in.")
        code = _gen_passcode()
        user.otp_code = code
        user.otp_expires_at = time.time() + OTP_TTL_SECONDS
        self._save()
        return user, code

    def verify_credentials(
        self,
        *,
        raw_email: str = "",
        code: str = "",
        password: str = "",
        invite_token: str = "",
        remember_token: str = "",
    ) -> AllowedUser:
        if remember_token and remember_token.strip():
            user = self.verify_remember_token(remember_token)
            if not user or not user.active:
                raise PermissionError("Saved browser session expired. Please sign in again.")
            user.last_login_at = _now_iso()
            self._save()
            return user

        if invite_token and invite_token.strip():
            user = self.get_by_invite(invite_token)
            if not user or not user.active:
                raise PermissionError("Invite link is invalid or access has been revoked.")
            user.last_login_at = _now_iso()
            self._save()
            return user

        email = validate_email(raw_email)
        user = self.users.get(email)
        if not user or not user.active:
            raise PermissionError(f"{email} is not authorized on Quantminds.in.")
        secret_val = (password or code or "").strip()
        if not secret_val:
            raise ValueError("Please enter your password or 6-digit access code.")

        otp_valid = (
            bool(user.otp_code)
            and time.time() <= user.otp_expires_at
            and secrets.compare_digest(user.otp_code, secret_val)
        )
        passcode_valid = bool(user.passcode) and secrets.compare_digest(user.passcode, secret_val)
        pw_valid = _verify_password(secret_val, user.password_hash)
        if not (otp_valid or passcode_valid or pw_valid):
            raise PermissionError("Invalid password or access code.")

        user.otp_code = ""
        user.otp_expires_at = 0.0
        user.last_login_at = _now_iso()
        self._save()
        return user

    def _create_signed_token(self, user: AllowedUser, *, kind: str, ttl: int) -> str:
        payload = {
            "email": user.email,
            "role": user.role,
            "kind": kind,
            "exp": int(time.time()) + ttl,
        }
        raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        body = _b64u_encode(raw)
        sig = hmac.new(
            self._effective_secret().encode("utf-8"),
            body.encode("ascii"),
            hashlib.sha256,
        ).digest()
        return f"{body}.{_b64u_encode(sig)}"

    def _verify_signed_token(self, token: str | None, *, expected_kind: str | None = None) -> AllowedUser | None:
        if not token or "." not in token:
            return None
        try:
            body, sig_b64 = token.strip().split(".", 1)
            expected_sig = hmac.new(
                self._effective_secret().encode("utf-8"),
                body.encode("ascii"),
                hashlib.sha256,
            ).digest()
            got_sig = _b64u_decode(sig_b64)
            if not hmac.compare_digest(expected_sig, got_sig):
                return None
            payload = json.loads(_b64u_decode(body).decode("utf-8"))
            kind = str(payload.get("kind") or "session")
            if expected_kind and kind != expected_kind:
                return None
            if int(payload.get("exp") or 0) < int(time.time()):
                return None
            email = normalize_email(str(payload.get("email") or ""))
            user = self.users.get(email)
            if not user or not user.active:
                return None
            return user
        except Exception:
            return None

    def create_session_token(self, user: AllowedUser, ttl: int = SESSION_TTL_SECONDS) -> str:
        return self._create_signed_token(user, kind="session", ttl=ttl)

    def verify_session_token(self, token: str | None) -> AllowedUser | None:
        return self._verify_signed_token(token, expected_kind="session")

    def create_remember_token(self, user: AllowedUser, ttl: int = REMEMBER_TTL_SECONDS) -> str:
        return self._create_signed_token(user, kind="remember", ttl=ttl)

    def verify_remember_token(self, token: str | None) -> AllowedUser | None:
        return self._verify_signed_token(token, expected_kind="remember")

    def export_sync_users(self) -> list[dict[str, Any]]:
        """Serialize full user records (including hashed passwords) for cross-instance persistence."""
        return [asdict(u) for u in self.users.values()]

    def merge_sync_users(self, records: list[dict[str, Any]]) -> bool:
        """Merge synced user records without wiping existing passwords or newer logins."""
        changed = False
        for raw in records or []:
            email = normalize_email(str(raw.get("email") or ""))
            if not email or not _EMAIL_RE.match(email):
                continue
            incoming_pw = str(raw.get("password_hash") or "")
            incoming_login = str(raw.get("last_login_at") or "")
            existing = self.users.get(email)
            if not existing:
                self.users[email] = AllowedUser(
                    email=email,
                    name=str(raw.get("name") or ""),
                    role="admin" if raw.get("role") == "admin" else "member",
                    active=bool(raw.get("active", True)),
                    passcode=str(raw.get("passcode") or self._default_passcode(email)),
                    password_hash=incoming_pw,
                    invite_token=str(raw.get("invite_token") or self._default_invite_token(email)),
                    created_at=str(raw.get("created_at") or _now_iso()),
                    last_login_at=incoming_login,
                    broker=str(raw.get("broker") or ""),
                    broker_app_id=str(raw.get("broker_app_id") or ""),
                    broker_secret_id=str(raw.get("broker_secret_id") or ""),
                    broker_access_token=str(raw.get("broker_access_token") or ""),
                    broker_redirect_uri=str(raw.get("broker_redirect_uri") or ""),
                )
                changed = True
                continue

            # Preserve deterministic or explicitly saved secrets/login state across ephemeral restarts.
            incoming_is_newer = bool(incoming_login and incoming_login > (existing.last_login_at or ""))
            if incoming_pw and (not existing.password_hash or incoming_is_newer):
                if existing.password_hash != incoming_pw:
                    existing.password_hash = incoming_pw
                    changed = True
            if raw.get("passcode") and (incoming_is_newer or not existing.last_login_at):
                if existing.passcode != str(raw["passcode"]):
                    existing.passcode = str(raw["passcode"])
                    changed = True
            if raw.get("invite_token") and (incoming_is_newer or not existing.last_login_at):
                if existing.invite_token != str(raw["invite_token"]):
                    existing.invite_token = str(raw["invite_token"])
                    changed = True
            if raw.get("broker") and (not existing.broker_access_token or incoming_is_newer):
                for attr, key in (
                    ("broker", "broker"),
                    ("broker_app_id", "broker_app_id"),
                    ("broker_secret_id", "broker_secret_id"),
                    ("broker_access_token", "broker_access_token"),
                    ("broker_redirect_uri", "broker_redirect_uri"),
                ):
                    val = str(raw.get(key) or "")
                    if val and getattr(existing, attr) != val:
                        setattr(existing, attr, val)
                        changed = True
            if incoming_is_newer:
                existing.last_login_at = incoming_login
                changed = True
        if changed:
            self._save()
        return changed


def send_access_email(
    *,
    to_email: str,
    user_name: str,
    code: str,
    invite_url: str,
    smtp_host: str,
    smtp_port: int,
    smtp_user: str,
    smtp_pass: str,
    smtp_from: str,
    site_url: str,
) -> tuple[bool, str]:
    """Send login code & one-click invite link via SMTP if configured."""
    if not (smtp_host and smtp_user and smtp_pass):
        return False, "SMTP not configured"

    sender = smtp_from.strip() or smtp_user.strip()
    display_site = site_url.strip() or "https://www.quantminds.in"

    msg = EmailMessage()
    msg["Subject"] = "Your Quantminds.in Login Access"
    msg["From"] = f"Quantminds.in <{sender}>"
    msg["To"] = to_email
    msg.set_content(
        f"Hello {user_name or to_email},\n\n"
        f"You have been granted access to Quantminds ({display_site}).\n\n"
        f"One-click sign-in link:\n{invite_url}\n\n"
        f"Or open {display_site}/login and enter:\n"
        f"  Email: {to_email}\n"
        f"  Access Code: {code}\n"
    )
    msg.add_alternative(
        f"""
        <div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;padding:24px;background:#0f172a;color:#e2e8f0;border-radius:12px;">
          <h2 style="margin:0 0 8px;color:#ffffff;">Quant<span style="color:#10c96f;">minds</span>.in</h2>
          <p style="color:#94a3b8;margin:0 0 18px;">Hello {user_name or to_email}, your access to Quantminds Live Terminal is active.</p>
          <a href="{invite_url}" style="display:inline-block;background:#10c96f;color:#052e16;font-weight:700;padding:10px 18px;border-radius:8px;text-decoration:none;">Sign In to Quantminds.in</a>
          <div style="margin-top:18px;padding:12px 14px;background:#1e293b;border-radius:8px;">
            <div style="font-size:12px;color:#94a3b8;">6-Digit Access Code</div>
            <div style="font-size:24px;font-weight:800;letter-spacing:4px;color:#ffffff;font-family:monospace;">{code}</div>
          </div>
          <p style="font-size:12px;color:#64748b;margin-top:16px;">If the button doesn't work, copy this link: {invite_url}</p>
        </div>
        """,
        subtype="html",
    )

    try:
        if smtp_port == 465:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=12) as server:
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=12) as server:
                server.starttls()
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        return True, f"Access email sent to {to_email}"
    except Exception as exc:
        return False, f"SMTP send failed: {exc}"
