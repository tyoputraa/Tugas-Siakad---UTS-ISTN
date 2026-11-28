from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.exceptions import UnauthorizedError
from app.models.entities import User
from app.security import create_session_token, decode_session_token, verify_password


class AuthService:
    """Service autentikasi berbasis session cookie bertanda tangan untuk Admin dan Mahasiswa."""

    SESSION_COOKIE_NAME = "spp_session"

    def __init__(self, db: Session) -> None:
        self.db = db

    def authenticate(self, username: str, password: str) -> tuple[User, str]:
        user = self.db.execute(
            select(User).where(User.username == username.strip())
        ).scalar_one_or_none()
        if user is None or not user.is_active or not verify_password(password, user.password_hash):
            raise UnauthorizedError("Username atau password salah.")

        token = create_session_token(
            {
                "user_id": user.id,
                "username": user.username,
                "role": user.role,
                "student_nim": user.student_nim,
                "full_name": user.full_name,
            }
        )
        return user, token

    def get_user_from_token(self, token: str | None) -> dict[str, Any] | None:
        if not token:
            return None
        payload = decode_session_token(token)
        if not payload:
            return None
        user = self.db.get(User, payload.get("user_id"))
        if user is None or not user.is_active:
            return None
        return user.to_dict()
