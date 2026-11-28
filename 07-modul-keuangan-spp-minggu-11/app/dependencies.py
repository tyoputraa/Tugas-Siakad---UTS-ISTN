from __future__ import annotations

from typing import Any

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.exceptions import ForbiddenError, UnauthorizedError
from app.services.auth_service import AuthService


def get_optional_user(
    request: Request, db: Session = Depends(get_db)
) -> dict[str, Any] | None:
    token = request.cookies.get(AuthService.SESSION_COOKIE_NAME)
    return AuthService(db).get_user_from_token(token)


def require_user(
    user: dict[str, Any] | None = Depends(get_optional_user),
) -> dict[str, Any]:
    if user is None:
        raise UnauthorizedError("Silakan login terlebih dahulu.")
    return user


def require_admin(
    user: dict[str, Any] = Depends(require_user),
) -> dict[str, Any]:
    if user.get("role") != "admin":
        raise ForbiddenError("Halaman atau aksi ini hanya dapat diakses oleh Admin Keuangan.")
    return user
