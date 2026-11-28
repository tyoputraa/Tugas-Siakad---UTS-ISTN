"""KRS Invalidator with strict state machine transitions (Actor.SYSTEM -> REVISION)."""

from __future__ import annotations

import json
from enum import Enum
from typing import Any
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.exceptions import ResourceNotFoundError, ValidationFailedError
from app.models.entities import KrsChangeHistory, KrsDetail, utcnow


class Actor(str, Enum):
    """Actors permitted to trigger KRS state transitions."""

    SYSTEM = "SYSTEM"
    SISTEM = "SYSTEM"  # Indonesian alias matching course slides (Actor.SISTEM)
    ADMIN = "ADMIN"
    STUDENT = "STUDENT"
    LECTURER = "LECTURER"


class KrsStatus(str, Enum):
    """Lifecycle states of a student KRS detail record."""

    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"
    ACTIVE = "ACTIVE"
    REVISION = "REVISION"
    REJECTED = "REJECTED"
    DROPPED = "DROPPED"


class InvalidKrsTransitionError(ValidationFailedError):
    """Raised when an illegal (previous_status, new_status, actor) KRS transition is attempted (HTTP 422)."""

    status_code = 422
    error_code = "INVALID_KRS_TRANSITION"


# Explicit state transition matrix: (from_status, to_status) -> allowed Actors
ALLOWED_KRS_TRANSITIONS: dict[tuple[KrsStatus, KrsStatus], set[Actor]] = {
    (KrsStatus.DRAFT, KrsStatus.SUBMITTED): {Actor.STUDENT},
    (KrsStatus.SUBMITTED, KrsStatus.APPROVED): {Actor.LECTURER, Actor.ADMIN},
    (KrsStatus.SUBMITTED, KrsStatus.ACTIVE): {Actor.ADMIN},
    (KrsStatus.SUBMITTED, KrsStatus.REVISION): {Actor.LECTURER, Actor.ADMIN},
    (KrsStatus.SUBMITTED, KrsStatus.REJECTED): {Actor.LECTURER, Actor.ADMIN},
    (KrsStatus.APPROVED, KrsStatus.ACTIVE): {Actor.ADMIN, Actor.SYSTEM},
    (KrsStatus.APPROVED, KrsStatus.REVISION): {Actor.SYSTEM, Actor.ADMIN},
    (KrsStatus.ACTIVE, KrsStatus.REVISION): {Actor.SYSTEM},
    (KrsStatus.ACTIVE, KrsStatus.DROPPED): {Actor.ADMIN},
    (KrsStatus.REVISION, KrsStatus.REVISION): {Actor.SYSTEM},
    (KrsStatus.REVISION, KrsStatus.SUBMITTED): {Actor.STUDENT},
    (KrsStatus.REVISION, KrsStatus.ACTIVE): {Actor.ADMIN},
    (KrsStatus.REVISION, KrsStatus.DROPPED): {Actor.STUDENT, Actor.ADMIN},
    (KrsStatus.REJECTED, KrsStatus.DRAFT): {Actor.STUDENT},
}


class KRSInvalidator:
    """Identifies and invalidates affected student KRS records via `krs_details.kelas_id`.

    Enforces automated `Actor.SYSTEM -> REVISION` transitions inside the caller's DB transaction
    and records full audit trails (previous_status, new_status, actor, reason, changed_at).
    """

    @staticmethod
    def validate_transition(
        previous_status: str | KrsStatus,
        new_status: str | KrsStatus,
        actor: str | Actor,
    ) -> tuple[KrsStatus, KrsStatus, Actor]:
        """Validate a KRS status transition against the state machine matrix."""
        try:
            prev_enum = (
                previous_status
                if isinstance(previous_status, KrsStatus)
                else KrsStatus(str(previous_status).upper())
            )
            new_enum = (
                new_status
                if isinstance(new_status, KrsStatus)
                else KrsStatus(str(new_status).upper())
            )
            actor_enum = (
                actor if isinstance(actor, Actor) else Actor(str(actor).upper())
            )
        except ValueError as exc:
            raise InvalidKrsTransitionError(
                f"Status atau actor KRS tidak valid: {exc}"
            ) from exc

        allowed_actors = ALLOWED_KRS_TRANSITIONS.get((prev_enum, new_enum), set())
        if actor_enum not in allowed_actors:
            raise InvalidKrsTransitionError(
                (
                    f"Transisi KRS ilegal: {prev_enum.value} -> {new_enum.value} "
                    f"tidak diizinkan untuk actor {actor_enum.value}."
                ),
                details={
                    "previous_status": prev_enum.value,
                    "new_status": new_enum.value,
                    "actor": actor_enum.value,
                    "allowed_actors": sorted(a.value for a in allowed_actors),
                },
            )
        return prev_enum, new_enum, actor_enum

    @staticmethod
    def get_affected_students(db: Session, class_id: int) -> list[dict[str, Any]]:
        """Return all students taking the class via `krs_details.kelas_id`."""
        stmt = (
            select(KrsDetail)
            .options(joinedload(KrsDetail.student))
            .where(KrsDetail.kelas_id == class_id)
        )
        rows = db.scalars(stmt).all()
        students: list[dict[str, Any]] = []
        for krs in rows:
            if krs.student is None:
                continue
            students.append(
                {
                    "id": krs.student.id,
                    "nim": krs.student.nim,
                    "name": krs.student.name,
                    "email": krs.student.email,
                    "phone": krs.student.phone,
                    "krs_detail_id": krs.id,
                    "krs_status": krs.status,
                }
            )
        return students

    def invalidate_for_class(
        self,
        db: Session,
        *,
        class_id: int,
        schedule_id: int | None,
        event_type: str,
        old_schedule: dict[str, Any] | None,
        new_schedule: dict[str, Any] | None,
        reason: str,
        actor: Actor = Actor.SYSTEM,
    ) -> tuple[list[KrsDetail], list[dict[str, Any]]]:
        """Transition all affected `krs_details` for `kelas_id` using `Actor.SYSTEM -> REVISION`.

        Participates in the caller's active database transaction (does not commit independently).
        Never modifies KRS rows belonging to other classes.
        """
        stmt = (
            select(KrsDetail)
            .options(joinedload(KrsDetail.student), joinedload(KrsDetail.course_class))
            .where(KrsDetail.kelas_id == class_id)
        )
        krs_rows = list(db.scalars(stmt).all())
        now = utcnow()
        old_json = (
            json.dumps(old_schedule, ensure_ascii=False) if old_schedule else None
        )
        new_json = (
            json.dumps(new_schedule, ensure_ascii=False) if new_schedule else None
        )

        invalidated_rows: list[KrsDetail] = []
        affected_students: list[dict[str, Any]] = []

        for krs in krs_rows:
            # Skip already DROPPED/REJECTED/DRAFT rows that are not active enrollments
            if krs.status in (
                KrsStatus.DROPPED.value,
                KrsStatus.REJECTED.value,
                KrsStatus.DRAFT.value,
            ):
                continue

            prev_enum, new_enum, actor_enum = self.validate_transition(
                krs.status, KrsStatus.REVISION, actor
            )
            krs.status = new_enum.value
            krs.invalidated_reason = reason
            krs.invalidated_at = now

            history = KrsChangeHistory(
                krs_detail_id=krs.id,
                schedule_id=schedule_id,
                event_type=event_type,
                previous_status=prev_enum.value,
                new_status=new_enum.value,
                actor=actor_enum.value,
                reason=reason,
                old_schedule_snapshot=old_json,
                new_schedule_snapshot=new_json,
                changed_at=now,
            )
            db.add(history)
            invalidated_rows.append(krs)

            if krs.student is not None:
                affected_students.append(
                    {
                        "id": krs.student.id,
                        "nim": krs.student.nim,
                        "name": krs.student.name,
                        "email": krs.student.email,
                        "phone": krs.student.phone,
                        "krs_detail_id": krs.id,
                        "krs_status": krs.status,
                    }
                )

        db.flush()
        return invalidated_rows, affected_students

    def transition_krs_status(
        self,
        db: Session,
        krs_detail_id: int,
        new_status: str | KrsStatus,
        actor: str | Actor,
        reason: str,
        *,
        event_type: str = "KRS_STATUS_CHANGED",
        commit: bool = True,
    ) -> KrsDetail:
        """Perform a validated single-record KRS status transition with audit trail."""
        krs = db.get(KrsDetail, krs_detail_id)
        if krs is None:
            raise ResourceNotFoundError(
                f"KRS dengan ID {krs_detail_id} tidak ditemukan."
            )

        prev_enum, new_enum, actor_enum = self.validate_transition(
            krs.status, new_status, actor
        )
        now = utcnow()
        krs.status = new_enum.value
        if new_enum == KrsStatus.REVISION:
            krs.invalidated_reason = reason
            krs.invalidated_at = now
        elif new_enum == KrsStatus.ACTIVE:
            krs.invalidated_reason = None
            krs.invalidated_at = None

        db.add(
            KrsChangeHistory(
                krs_detail_id=krs.id,
                schedule_id=None,
                event_type=event_type,
                previous_status=prev_enum.value,
                new_status=new_enum.value,
                actor=actor_enum.value,
                reason=reason,
                changed_at=now,
            )
        )
        if commit:
            db.commit()
            db.refresh(krs)
        else:
            db.flush()
        return krs
