"""Utilitas keamanan untuk hashing password dan session cookie bertanda tangan."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Optional

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.core.config import settings

SESSION_COOKIE_NAME = "siakad_session"
SESSION_MAX_AGE_SECONDS = 60 * 60 * 12  # 12 jam

_serializer = URLSafeTimedSerializer(settings.SECRET_KEY, salt="siakad-auth-v1")


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Hash password menggunakan PBKDF2-HMAC-SHA256 dengan salt acak."""
    salt_hex = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt_hex.encode("utf-8"), 120_000
    )
    return f"pbkdf2_sha256${salt_hex}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifikasi password terhadap hash tersimpan secara constant-time."""
    try:
        scheme, salt_hex, expected_hex = stored_hash.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        computed = hash_password(password, salt=salt_hex)
        return hmac.compare_digest(computed, stored_hash)
    except ValueError:
        return False


def create_session_token(user_id: int, username: str, role: str, full_name: str) -> str:
    """Buat token session bertanda tangan untuk cookie browser."""
    return _serializer.dumps(
        {
            "user_id": user_id,
            "username": username,
            "role": role,
            "full_name": full_name,
        }
    )


def parse_session_token(token: Optional[str]) -> Optional[dict]:
    """Decode dan verifikasi token session cookie."""
    if not token:
        return None
    try:
        data = _serializer.loads(token, max_age=SESSION_MAX_AGE_SECONDS)
        if isinstance(data, dict) and "user_id" in data:
            return data
        return None
    except (BadSignature, SignatureExpired):
        return None
