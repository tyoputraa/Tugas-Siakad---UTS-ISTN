from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_optional_user
from app.schemas import LoginRequest
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login")
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, token = AuthService(db).authenticate(payload.username, payload.password)
    response.set_cookie(
        key=AuthService.SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=86400 * 7,
        path="/",
    )
    return {
        "ok": True,
        "message": f"Selamat datang, {user.full_name}!",
        "user": user.to_dict(),
    }


@router.post("/logout")
def logout(response: Response) -> dict[str, Any]:
    response.delete_cookie(key=AuthService.SESSION_COOKIE_NAME, path="/")
    return {"ok": True, "message": "Anda berhasil keluar dari sesi."}


@router.get("/me")
def current_user(
    user: dict[str, Any] | None = Depends(get_optional_user),
) -> dict[str, Any]:
    return {"authenticated": user is not None, "user": user}
