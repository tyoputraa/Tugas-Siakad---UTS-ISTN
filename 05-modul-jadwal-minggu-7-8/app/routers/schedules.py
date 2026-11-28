"""REST API endpoints for Schedules CRUD and Conflict Detection."""

from __future__ import annotations

from typing import Any, Literal
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.algorithms.conflict_detector import benchmark_conflict_detectors
from app.database import get_db
from app.schemas.schemas import ScheduleCreate, ScheduleOut, ScheduleUpdate
from app.services.calendar_service import export_schedules_to_ics
from app.services.scheduling_service import SchedulingService

router = APIRouter(prefix="/api", tags=["Schedules & Conflicts"])
scheduling_service = SchedulingService()


def _to_schedule_out(
    schedule: Any,
    notifications_sent: int | None = None,
    impacted_krs_count: int | None = None,
) -> ScheduleOut:
    snap = SchedulingService.serialize_schedule_snapshot(schedule)
    return ScheduleOut(
        **snap,
        notifications_sent=notifications_sent,
        impacted_krs_count=impacted_krs_count,
    )


@router.post(
    "/schedules",
    response_model=ScheduleOut,
    status_code=status.HTTP_201_CREATED,
    summary="Buat jadwal kuliah baru (validasi kapasitas & deteksi bentrok)",
)
def create_schedule(
    payload: ScheduleCreate, db: Session = Depends(get_db)
) -> ScheduleOut:
    schedule, notifications = scheduling_service.create_schedule(
        db,
        day=payload.day,
        start_time=payload.start_time,
        end_time=payload.end_time,
        room_id=payload.room_id,
        lecturer_id=payload.lecturer_id,
        class_id=payload.class_id,
        notes=payload.notes,
    )
    return _to_schedule_out(schedule, notifications_sent=len(notifications))


@router.get(
    "/schedules",
    response_model=list[ScheduleOut],
    summary="Daftar seluruh jadwal perkuliahan dengan filter hari, dosen, ruangan, kelas",
)
def list_schedules(
    day: str | None = Query(default=None),
    room_id: int | None = Query(default=None),
    lecturer_id: int | None = Query(default=None),
    class_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[ScheduleOut]:
    schedules = scheduling_service.list_schedules(
        db, day=day, room_id=room_id, lecturer_id=lecturer_id, class_id=class_id
    )
    return [_to_schedule_out(s) for s in schedules]


@router.get(
    "/schedules/export.ics",
    summary="Ekspor jadwal perkuliahan ke format iCalendar (.ics) RFC 5545",
)
def export_schedules_ics(
    day: str | None = Query(default=None),
    room_id: int | None = Query(default=None),
    lecturer_id: int | None = Query(default=None),
    class_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> Response:
    schedules = scheduling_service.list_schedules(
        db, day=day, room_id=room_id, lecturer_id=lecturer_id, class_id=class_id
    )
    ics_content = export_schedules_to_ics(schedules)
    return Response(
        content=ics_content,
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="jadwal-perkuliahan.ics"'
        },
    )


@router.get(
    "/schedules/{schedule_id}/export.ics",
    summary="Ekspor satu jadwal perkuliahan ke format iCalendar (.ics)",
)
def export_single_schedule_ics(
    schedule_id: int, db: Session = Depends(get_db)
) -> Response:
    schedule = scheduling_service.get_schedule(db, schedule_id)
    ics_content = export_schedules_to_ics([schedule])
    return Response(
        content=ics_content,
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="jadwal-{schedule_id}.ics"'
        },
    )


@router.get(
    "/schedules/{schedule_id}",
    response_model=ScheduleOut,
    summary="Ambil detail satu jadwal berdasarkan ID",
)
def get_schedule(schedule_id: int, db: Session = Depends(get_db)) -> ScheduleOut:
    schedule = scheduling_service.get_schedule(db, schedule_id)
    return _to_schedule_out(schedule)


@router.put(
    "/schedules/{schedule_id}",
    response_model=ScheduleOut,
    summary="Perbarui jadwal (validasi bentrok, kapasitas, invalidasi KRS, Observer notify)",
)
def update_schedule(
    schedule_id: int, payload: ScheduleUpdate, db: Session = Depends(get_db)
) -> ScheduleOut:
    schedule, notifications, impacted_krs = scheduling_service.update_schedule(
        db,
        schedule_id,
        day=payload.day,
        start_time=payload.start_time,
        end_time=payload.end_time,
        room_id=payload.room_id,
        lecturer_id=payload.lecturer_id,
        class_id=payload.class_id,
        notes=payload.notes,
        reason=payload.reason or "Perubahan jadwal perkuliahan oleh Admin",
    )
    return _to_schedule_out(
        schedule,
        notifications_sent=len(notifications),
        impacted_krs_count=impacted_krs,
    )


@router.delete(
    "/schedules/{schedule_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Hapus jadwal (invalidasi KRS terdampak & kirim notifikasi Observer)",
)
def delete_schedule(schedule_id: int, db: Session = Depends(get_db)) -> Response:
    scheduling_service.delete_schedule(db, schedule_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/conflicts",
    summary="Deteksi dan tampilkan seluruh bentrok jadwal (Sweep Line / Interval Tree)",
)
def get_conflicts(
    method: Literal["sweep", "interval_tree"] = Query(default="sweep"),
    include_benchmark: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    schedules = scheduling_service.list_schedules(db)
    conflicts = scheduling_service.detect_all_conflicts(db, method=method)

    summary = {
        "total_conflicts": len(conflicts),
        "room_conflict": sum(1 for c in conflicts if c.conflict_type == "room_conflict"),
        "lecturer_conflict": sum(
            1 for c in conflicts if c.conflict_type == "lecturer_conflict"
        ),
        "time_overlap": sum(1 for c in conflicts if c.conflict_type == "time_overlap"),
    }

    response: dict[str, Any] = {
        "algorithm": "sweep_line" if method == "sweep" else "interval_tree",
        "total_schedules_checked": len(schedules),
        "summary": summary,
        "conflicts": [c.to_dict() for c in conflicts],
    }
    if include_benchmark:
        response["benchmark"] = benchmark_conflict_detectors(schedules)
    return response
