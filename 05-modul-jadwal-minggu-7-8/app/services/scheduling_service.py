"""Core SchedulingService: Minggu 7 CRUD/Validation/Locking integrated with Minggu 8 Outbox, Observer, and KRSInvalidator."""

from __future__ import annotations

from typing import Any, Literal
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.algorithms.conflict_detector import (
    VALID_DAYS,
    ConflictDetail,
    ScheduleSlot,
    detect_schedule_conflict,
    normalize_day,
    normalize_schedule_slot,
    time_to_minutes,
)
from app.exceptions import (
    CapacityExceededError,
    ResourceNotFoundError,
    ScheduleConflictError,
    ValidationFailedError,
)
from app.models.entities import CourseClass, Lecturer, Room, Schedule
from app.observers.base import ScheduleEvent, ScheduleSubject
from app.observers.concrete import build_default_notification_manager
from app.services.krs_invalidator import Actor, KRSInvalidator
from app.services.locking import ScheduleLockManager, schedule_lock_manager
from app.services.outbox_service import OutboxDispatcher


class SchedulingService:
    """Orchestrates all schedule mutations with strict invariant enforcement,
    atomic Outbox enqueue + post-commit OutboxDispatcher, and KRSInvalidator (`Actor.SYSTEM -> REVISION`)."""

    def __init__(
        self,
        subject: ScheduleSubject | None = None,
        lock_manager: ScheduleLockManager | None = None,
        outbox_dispatcher: OutboxDispatcher | None = None,
        krs_invalidator: KRSInvalidator | None = None,
        auto_dispatch_outbox: bool = True,
    ) -> None:
        self.subject: ScheduleSubject = subject or build_default_notification_manager()
        self.lock_manager: ScheduleLockManager = lock_manager or schedule_lock_manager
        self.outbox_dispatcher: OutboxDispatcher = outbox_dispatcher or OutboxDispatcher(
            subject=self.subject
        )
        self.krs_invalidator: KRSInvalidator = krs_invalidator or KRSInvalidator()
        self.auto_dispatch_outbox = auto_dispatch_outbox

    @staticmethod
    def validate_schedule_time_and_day(day: str, start_time: str, end_time: str) -> str:
        """Validate day name and half-open time interval [start_time, end_time)."""
        norm_day = normalize_day(day)
        if norm_day not in VALID_DAYS:
            raise ValidationFailedError(
                f"Hari tidak valid: '{day}'. Pilihan valid: {', '.join(VALID_DAYS)}."
            )
        try:
            start_min = time_to_minutes(start_time)
            end_min = time_to_minutes(end_time)
        except ValueError as exc:
            raise ValidationFailedError(str(exc)) from exc

        if start_min >= end_min:
            raise ValidationFailedError(
                f"Jam mulai ({start_time}) harus lebih awal dari jam selesai ({end_time})."
            )
        return norm_day

    @staticmethod
    def check_capacity(room: Room, course_class: CourseClass) -> None:
        """Enforce hard constraint: enrolled_students <= room.capacity."""
        if course_class.enrolled_students > room.capacity:
            raise CapacityExceededError(
                (
                    f"Kapasitas ruangan tidak mencukupi: kelas {course_class.code} "
                    f"({course_class.course_name}) memiliki {course_class.enrolled_students} mahasiswa, "
                    f"sedangkan ruangan {room.code} ({room.name}) hanya berkapasitas {room.capacity} kursi."
                ),
                details={
                    "room_id": room.id,
                    "room_code": room.code,
                    "room_capacity": room.capacity,
                    "class_id": course_class.id,
                    "class_code": course_class.code,
                    "enrolled_students": course_class.enrolled_students,
                },
            )

    @staticmethod
    def serialize_schedule_snapshot(schedule: Schedule) -> dict[str, Any]:
        return {
            "id": schedule.id,
            "day": schedule.day,
            "start_time": schedule.start_time,
            "end_time": schedule.end_time,
            "room_id": schedule.room_id,
            "room_code": schedule.room.code if schedule.room else None,
            "room_name": f"{schedule.room.code} - {schedule.room.name}"
            if schedule.room
            else str(schedule.room_id),
            "room_capacity": schedule.room.capacity if schedule.room else None,
            "lecturer_id": schedule.lecturer_id,
            "lecturer_name": schedule.lecturer.name
            if schedule.lecturer
            else str(schedule.lecturer_id),
            "class_id": schedule.class_id,
            "class_code": schedule.course_class.code if schedule.course_class else None,
            "class_name": schedule.course_class.class_name
            if schedule.course_class
            else None,
            "course_name": schedule.course_class.course_name
            if schedule.course_class
            else None,
            "enrolled_students": schedule.course_class.enrolled_students
            if schedule.course_class
            else 0,
            "status": schedule.status,
            "notes": schedule.notes,
        }

    @staticmethod
    def _load_schedule_with_relations(db: Session, schedule_id: int) -> Schedule | None:
        stmt = (
            select(Schedule)
            .options(
                joinedload(Schedule.room),
                joinedload(Schedule.lecturer),
                joinedload(Schedule.course_class),
            )
            .where(Schedule.id == schedule_id)
        )
        return db.scalars(stmt).first()

    @staticmethod
    def _load_all_schedules_with_relations(
        db: Session,
        day: str | None = None,
        room_id: int | None = None,
        lecturer_id: int | None = None,
        class_id: int | None = None,
    ) -> list[Schedule]:
        stmt = select(Schedule).options(
            joinedload(Schedule.room),
            joinedload(Schedule.lecturer),
            joinedload(Schedule.course_class),
        )
        if day:
            stmt = stmt.where(Schedule.day == normalize_day(day))
        if room_id is not None:
            stmt = stmt.where(Schedule.room_id == room_id)
        if lecturer_id is not None:
            stmt = stmt.where(Schedule.lecturer_id == lecturer_id)
        if class_id is not None:
            stmt = stmt.where(Schedule.class_id == class_id)
        stmt = stmt.order_by(Schedule.day, Schedule.start_time, Schedule.id)
        return list(db.scalars(stmt).all())

    def get_schedule(self, db: Session, schedule_id: int) -> Schedule:
        sched = self._load_schedule_with_relations(db, schedule_id)
        if sched is None:
            raise ResourceNotFoundError(
                f"Jadwal dengan ID {schedule_id} tidak ditemukan."
            )
        return sched

    def list_schedules(
        self,
        db: Session,
        day: str | None = None,
        room_id: int | None = None,
        lecturer_id: int | None = None,
        class_id: int | None = None,
    ) -> list[Schedule]:
        return self._load_all_schedules_with_relations(
            db, day=day, room_id=room_id, lecturer_id=lecturer_id, class_id=class_id
        )

    def detect_all_conflicts(
        self,
        db: Session,
        method: Literal["sweep", "interval_tree"] = "sweep",
    ) -> list[ConflictDetail]:
        schedules = self._load_all_schedules_with_relations(db)
        return detect_schedule_conflict(schedules, method=method)

    def _check_candidate_conflicts(
        self,
        db: Session,
        day: str,
        start_time: str,
        end_time: str,
        room: Room,
        lecturer: Lecturer,
        course_class: CourseClass,
        exclude_schedule_id: int | None = None,
    ) -> list[ConflictDetail]:
        existing = self._load_all_schedules_with_relations(db, day=day)
        slots: list[ScheduleSlot] = [
            normalize_schedule_slot(s)
            for s in existing
            if exclude_schedule_id is None or s.id != exclude_schedule_id
        ]
        candidate_id = "__candidate__"
        candidate_slot = ScheduleSlot(
            id=candidate_id,
            day=day,
            start_time=start_time,
            end_time=end_time,
            room_id=room.id,
            room_name=f"{room.code} - {room.name}",
            lecturer_id=lecturer.id,
            lecturer_name=lecturer.name,
            class_id=course_class.id,
            class_name=f"{course_class.code} ({course_class.course_name})",
            course_name=course_class.course_name,
            enrolled_students=course_class.enrolled_students,
        )
        slots.append(candidate_slot)

        all_conflicts = detect_schedule_conflict(slots, method="sweep")
        return [
            c
            for c in all_conflicts
            if str(c.schedule_1["id"]) == candidate_id
            or str(c.schedule_2["id"]) == candidate_id
        ]

    def create_schedule(
        self,
        db: Session,
        *,
        day: str,
        start_time: str,
        end_time: str,
        room_id: int,
        lecturer_id: int,
        class_id: int,
        notes: str | None = None,
        idempotency_key: str | None = None,
    ) -> tuple[Schedule, list[dict[str, Any]]]:
        """Create a schedule + enqueue OutboxEvent atomically, then dispatch AFTER commit."""
        norm_day = self.validate_schedule_time_and_day(day, start_time, end_time)

        outbox_event_id: int
        with self.lock_manager.acquire(db, room_id=room_id, lecturer_id=lecturer_id):
            try:
                room = db.get(Room, room_id)
                if room is None:
                    raise ValidationFailedError(
                        f"Ruangan dengan ID {room_id} tidak ditemukan."
                    )

                lecturer = db.get(Lecturer, lecturer_id)
                if lecturer is None:
                    raise ValidationFailedError(
                        f"Dosen dengan ID {lecturer_id} tidak ditemukan."
                    )

                course_class = db.get(CourseClass, class_id)
                if course_class is None:
                    raise ValidationFailedError(
                        f"Kelas dengan ID {class_id} tidak ditemukan."
                    )

                self.check_capacity(room, course_class)

                conflicts = self._check_candidate_conflicts(
                    db=db,
                    day=norm_day,
                    start_time=start_time,
                    end_time=end_time,
                    room=room,
                    lecturer=lecturer,
                    course_class=course_class,
                )
                if conflicts:
                    raise ScheduleConflictError(
                        f"Terdeteksi {len(conflicts)} bentrok jadwal. Penyimpanan ditolak.",
                        details={"conflicts": [c.to_dict() for c in conflicts]},
                    )

                schedule = Schedule(
                    day=norm_day,
                    start_time=start_time,
                    end_time=end_time,
                    room_id=room.id,
                    lecturer_id=lecturer.id,
                    class_id=course_class.id,
                    status="ACTIVE",
                    notes=notes,
                )
                db.add(schedule)
                db.flush()

                schedule = self._load_schedule_with_relations(db, schedule.id)  # type: ignore[assignment]
                assert schedule is not None
                new_snap = self.serialize_schedule_snapshot(schedule)
                affected_students = self.krs_invalidator.get_affected_students(
                    db, course_class.id
                )

                event = ScheduleEvent(
                    event_type="SCHEDULE_CREATED",
                    schedule_id=schedule.id,
                    old_schedule=None,
                    new_schedule=new_snap,
                    affected_students=affected_students,
                    affected_lecturers=[
                        {
                            "id": lecturer.id,
                            "name": lecturer.name,
                            "email": lecturer.email,
                            "phone": lecturer.phone,
                        }
                    ],
                    reason="Jadwal perkuliahan baru berhasil dibuat",
                )

                # Outbox Pattern: persist event in SAME transaction; DO NOT notify before commit!
                outbox_row = OutboxDispatcher.enqueue_event(
                    db,
                    event_type="SCHEDULE_CREATED",
                    event=event,
                    idempotency_key=idempotency_key,
                )
                outbox_event_id = outbox_row.id

                db.commit()
            except Exception:
                db.rollback()
                raise

        # Post-commit dispatch via OutboxDispatcher -> ScheduleSubject -> Observers
        dispatched: list[dict[str, Any]] = []
        if self.auto_dispatch_outbox:
            dispatch_result = self.outbox_dispatcher.dispatch_event(db, outbox_event_id)
            dispatched = dispatch_result.get("notifications", [])

        return schedule, dispatched

    def update_schedule(
        self,
        db: Session,
        schedule_id: int,
        *,
        day: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
        room_id: int | None = None,
        lecturer_id: int | None = None,
        class_id: int | None = None,
        notes: str | None = None,
        reason: str = "Perubahan jadwal perkuliahan oleh Admin",
        idempotency_key: str | None = None,
    ) -> tuple[Schedule, list[dict[str, Any]], int]:
        """Update schedule + KRSInvalidator (`Actor.SYSTEM -> REVISION`) + OutboxEvent atomically, then dispatch AFTER commit."""
        outbox_event_id: int
        with self.lock_manager.acquire(db, room_id=room_id, lecturer_id=lecturer_id):
            try:
                existing = self._load_schedule_with_relations(db, schedule_id)
                if existing is None:
                    raise ResourceNotFoundError(
                        f"Jadwal dengan ID {schedule_id} tidak ditemukan."
                    )

                old_snap = self.serialize_schedule_snapshot(existing)
                old_class_id = existing.class_id
                old_lecturer = existing.lecturer

                target_day = day if day is not None else existing.day
                target_start = (
                    start_time if start_time is not None else existing.start_time
                )
                target_end = end_time if end_time is not None else existing.end_time
                target_room_id = room_id if room_id is not None else existing.room_id
                target_lecturer_id = (
                    lecturer_id if lecturer_id is not None else existing.lecturer_id
                )
                target_class_id = (
                    class_id if class_id is not None else existing.class_id
                )

                norm_day = self.validate_schedule_time_and_day(
                    target_day, target_start, target_end
                )

                room = db.get(Room, target_room_id)
                if room is None:
                    raise ValidationFailedError(
                        f"Ruangan dengan ID {target_room_id} tidak ditemukan."
                    )

                lecturer = db.get(Lecturer, target_lecturer_id)
                if lecturer is None:
                    raise ValidationFailedError(
                        f"Dosen dengan ID {target_lecturer_id} tidak ditemukan."
                    )

                course_class = db.get(CourseClass, target_class_id)
                if course_class is None:
                    raise ValidationFailedError(
                        f"Kelas dengan ID {target_class_id} tidak ditemukan."
                    )

                self.check_capacity(room, course_class)

                conflicts = self._check_candidate_conflicts(
                    db=db,
                    day=norm_day,
                    start_time=target_start,
                    end_time=target_end,
                    room=room,
                    lecturer=lecturer,
                    course_class=course_class,
                    exclude_schedule_id=schedule_id,
                )
                if conflicts:
                    raise ScheduleConflictError(
                        f"Perubahan ditolak karena menyebabkan {len(conflicts)} bentrok jadwal.",
                        details={"conflicts": [c.to_dict() for c in conflicts]},
                    )

                existing.day = norm_day
                existing.start_time = target_start
                existing.end_time = target_end
                existing.room_id = room.id
                existing.room = room
                existing.lecturer_id = lecturer.id
                existing.lecturer = lecturer
                existing.class_id = course_class.id
                existing.course_class = course_class
                if notes is not None:
                    existing.notes = notes
                db.flush()

                updated = self._load_schedule_with_relations(db, schedule_id)
                assert updated is not None
                new_snap = self.serialize_schedule_snapshot(updated)

                # Atomic KRSInvalidator: Actor.SYSTEM -> REVISION inside the same transaction
                impacted_class_ids = {old_class_id, course_class.id}
                all_affected_students: list[dict[str, Any]] = []
                impacted_krs_count = 0
                seen_student_ids: set[int] = set()

                for cid in impacted_class_ids:
                    krs_rows, students = self.krs_invalidator.invalidate_for_class(
                        db=db,
                        class_id=cid,
                        schedule_id=schedule_id,
                        event_type="SCHEDULE_CHANGED",
                        old_schedule=old_snap,
                        new_schedule=new_snap,
                        reason=reason,
                        actor=Actor.SYSTEM,
                    )
                    impacted_krs_count += len(krs_rows)
                    for st in students:
                        if st["id"] not in seen_student_ids:
                            seen_student_ids.add(st["id"])
                            all_affected_students.append(st)

                affected_lecturers = [
                    {
                        "id": lecturer.id,
                        "name": lecturer.name,
                        "email": lecturer.email,
                        "phone": lecturer.phone,
                    }
                ]
                if old_lecturer and old_lecturer.id != lecturer.id:
                    affected_lecturers.append(
                        {
                            "id": old_lecturer.id,
                            "name": old_lecturer.name,
                            "email": old_lecturer.email,
                            "phone": old_lecturer.phone,
                        }
                    )

                event = ScheduleEvent(
                    event_type="SCHEDULE_CHANGED",
                    schedule_id=schedule_id,
                    old_schedule=old_snap,
                    new_schedule=new_snap,
                    affected_students=all_affected_students,
                    affected_lecturers=affected_lecturers,
                    reason=reason,
                )

                # Outbox Pattern: persist event in SAME transaction; DO NOT notify before commit!
                outbox_row = OutboxDispatcher.enqueue_event(
                    db,
                    event_type="SCHEDULE_CHANGED",
                    event=event,
                    idempotency_key=idempotency_key,
                )
                outbox_event_id = outbox_row.id

                db.commit()
            except Exception:
                db.rollback()
                raise

        # Post-commit dispatch via OutboxDispatcher -> ScheduleSubject -> Observers
        dispatched: list[dict[str, Any]] = []
        if self.auto_dispatch_outbox:
            dispatch_result = self.outbox_dispatcher.dispatch_event(db, outbox_event_id)
            dispatched = dispatch_result.get("notifications", [])

        return updated, dispatched, impacted_krs_count

    def delete_schedule(
        self,
        db: Session,
        schedule_id: int,
        reason: str = "Jadwal perkuliahan dihapus oleh Admin",
        idempotency_key: str | None = None,
    ) -> tuple[dict[str, Any], list[dict[str, Any]], int]:
        """Delete schedule + KRSInvalidator + OutboxEvent atomically, then dispatch AFTER commit."""
        outbox_event_id: int
        with self.lock_manager.acquire(db):
            try:
                existing = self._load_schedule_with_relations(db, schedule_id)
                if existing is None:
                    raise ResourceNotFoundError(
                        f"Jadwal dengan ID {schedule_id} tidak ditemukan."
                    )

                old_snap = self.serialize_schedule_snapshot(existing)
                class_id = existing.class_id
                lecturer = existing.lecturer

                krs_rows, affected_students = self.krs_invalidator.invalidate_for_class(
                    db=db,
                    class_id=class_id,
                    schedule_id=schedule_id,
                    event_type="SCHEDULE_DELETED",
                    old_schedule=old_snap,
                    new_schedule=None,
                    reason=reason,
                    actor=Actor.SYSTEM,
                )

                db.delete(existing)
                db.flush()

                affected_lecturers = []
                if lecturer is not None:
                    affected_lecturers.append(
                        {
                            "id": lecturer.id,
                            "name": lecturer.name,
                            "email": lecturer.email,
                            "phone": lecturer.phone,
                        }
                    )

                event = ScheduleEvent(
                    event_type="SCHEDULE_DELETED",
                    schedule_id=schedule_id,
                    old_schedule=old_snap,
                    new_schedule=None,
                    affected_students=affected_students,
                    affected_lecturers=affected_lecturers,
                    reason=reason,
                )

                outbox_row = OutboxDispatcher.enqueue_event(
                    db,
                    event_type="SCHEDULE_DELETED",
                    event=event,
                    idempotency_key=idempotency_key,
                )
                outbox_event_id = outbox_row.id

                db.commit()
            except Exception:
                db.rollback()
                raise

        dispatched: list[dict[str, Any]] = []
        if self.auto_dispatch_outbox:
            dispatch_result = self.outbox_dispatcher.dispatch_event(db, outbox_event_id)
            dispatched = dispatch_result.get("notifications", [])

        return old_snap, dispatched, len(krs_rows)
