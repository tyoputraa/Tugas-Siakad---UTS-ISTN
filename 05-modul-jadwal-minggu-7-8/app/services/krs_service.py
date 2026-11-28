"""KRS Integration Service facade delegating to KRSInvalidator."""

from __future__ import annotations

from typing import Any
from sqlalchemy.orm import Session

from app.models.entities import KrsDetail
from app.services.krs_invalidator import Actor, KRSInvalidator, KrsStatus


class KrsService:
    """Backward-compatible service facade backed by `KRSInvalidator`."""

    _invalidator = KRSInvalidator()

    @staticmethod
    def get_affected_students(db: Session, class_id: int) -> list[dict[str, Any]]:
        return KRSInvalidator.get_affected_students(db, class_id)

    @classmethod
    def invalidate_affected_krs(
        cls,
        db: Session,
        class_id: int,
        schedule_id: int | None,
        event_type: str,
        old_schedule: dict[str, Any] | None,
        new_schedule: dict[str, Any] | None,
        reason: str,
    ) -> tuple[list[KrsDetail], list[dict[str, Any]]]:
        return cls._invalidator.invalidate_for_class(
            db,
            class_id=class_id,
            schedule_id=schedule_id,
            event_type=event_type,
            old_schedule=old_schedule,
            new_schedule=new_schedule,
            reason=reason,
            actor=Actor.SYSTEM,
        )

    @classmethod
    def revalidate_krs(
        cls,
        db: Session,
        krs_detail_id: int,
        note: str = "Diverifikasi ulang oleh Admin Akademik",
    ) -> KrsDetail:
        return cls._invalidator.transition_krs_status(
            db,
            krs_detail_id=krs_detail_id,
            new_status=KrsStatus.ACTIVE,
            actor=Actor.ADMIN,
            reason=note,
            event_type="KRS_REVALIDATED",
            commit=True,
        )
