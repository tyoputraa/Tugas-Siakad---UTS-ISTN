"""Domain-specific exceptions mapped to REST HTTP status codes."""

from __future__ import annotations

from typing import Any


class DomainError(Exception):
    """Base domain exception."""

    status_code: int = 400
    error_code: str = "DOMAIN_ERROR"

    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class ResourceNotFoundError(DomainError):
    """Raised when an entity cannot be found (HTTP 404)."""

    status_code = 404
    error_code = "NOT_FOUND"


class ValidationFailedError(DomainError):
    """Raised when business input validation fails (HTTP 422)."""

    status_code = 422
    error_code = "VALIDATION_ERROR"


class CapacityExceededError(ValidationFailedError):
    """Raised when class enrolled_students exceeds room capacity (HTTP 422)."""

    status_code = 422
    error_code = "CAPACITY_EXCEEDED"


class ScheduleConflictError(DomainError):
    """Raised when a schedule conflicts with existing schedules (HTTP 409)."""

    status_code = 409
    error_code = "SCHEDULE_CONFLICT"


class DuplicateResourceError(DomainError):
    """Raised when unique constraints are violated (HTTP 409)."""

    status_code = 409
    error_code = "DUPLICATE_RESOURCE"
