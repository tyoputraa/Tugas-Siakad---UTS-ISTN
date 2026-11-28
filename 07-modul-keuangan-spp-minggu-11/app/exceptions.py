from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base exception untuk seluruh domain error pada Modul Keuangan SPP."""

    status_code: int = 400
    error_code: str = "APP_ERROR"

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        self.details = details or {}


class ValidationError(AppError):
    status_code = 400
    error_code = "VALIDATION_ERROR"


class NotFoundError(AppError):
    status_code = 404
    error_code = "NOT_FOUND"


class DuplicateResourceError(AppError):
    status_code = 409
    error_code = "DUPLICATE_RESOURCE"


class InvalidSignatureError(AppError):
    status_code = 401
    error_code = "INVALID_SIGNATURE"


class UnauthorizedError(AppError):
    status_code = 401
    error_code = "UNAUTHORIZED"


class ForbiddenError(AppError):
    status_code = 403
    error_code = "FORBIDDEN"


class KRSBlockedError(AppError):
    status_code = 403
    error_code = "KRS_BLOCKED"
