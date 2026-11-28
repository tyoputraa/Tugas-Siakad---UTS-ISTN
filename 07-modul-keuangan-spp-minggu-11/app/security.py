from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Any

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.config import get_settings

PBKDF2_ITERATIONS = 120_000


def hash_password(password: str, salt: str | None = None) -> str:
    """Hash password menggunakan PBKDF2-HMAC-SHA256 dengan salt acak."""
    salt_hex = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_hex.encode("utf-8"),
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt_hex}${dk.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    """Verifikasi password secara constant-time."""
    try:
        scheme, iter_str, salt_hex, expected_hex = password_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        dk = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt_hex.encode("utf-8"),
            iterations,
        )
        return hmac.compare_digest(dk.hex(), expected_hex)
    except (ValueError, TypeError):
        return False


def create_session_token(payload: dict[str, Any]) -> str:
    settings = get_settings()
    serializer = URLSafeTimedSerializer(settings.secret_key, salt="spp-auth-session")
    return serializer.dumps(payload)


def decode_session_token(token: str, max_age: int = 86400 * 7) -> dict[str, Any] | None:
    settings = get_settings()
    serializer = URLSafeTimedSerializer(settings.secret_key, salt="spp-auth-session")
    try:
        data = serializer.loads(token, max_age=max_age)
        return data if isinstance(data, dict) else None
    except (BadSignature, SignatureExpired):
        return None


def compute_webhook_signature(
    transaction_id: str,
    billing_id: int,
    amount: int,
    status: str,
    secret: str | None = None,
) -> str:
    """Menghitung HMAC-SHA256 signature untuk payload webhook payment gateway.

    Format canonical message:
    `<transaction_id>|<billing_id>|<amount>|<status>`
    """
    key = (secret or get_settings().webhook_secret).encode("utf-8")
    canonical = f"{transaction_id}|{int(billing_id)}|{int(amount)}|{str(status).strip().lower()}"
    return hmac.new(key, canonical.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_webhook_signature(
    transaction_id: str,
    billing_id: int,
    amount: int,
    status: str,
    provided_signature: str,
    secret: str | None = None,
) -> bool:
    if not provided_signature:
        return False
    expected = compute_webhook_signature(
        transaction_id=transaction_id,
        billing_id=billing_id,
        amount=amount,
        status=status,
        secret=secret,
    )
    return hmac.compare_digest(expected, provided_signature.strip().lower())
