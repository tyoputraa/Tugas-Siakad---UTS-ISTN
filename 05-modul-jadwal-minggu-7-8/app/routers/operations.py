"""REST API endpoints for Dashboard Summary, AI Rescheduling (`saring_saran`), Outbox Pattern, Notifications, and KRS Integration."""

from __future__ import annotations

import json
from typing import Any
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.algorithms.conflict_detector import benchmark_conflict_detectors
from app.database import get_db
from app.exceptions import ResourceNotFoundError
from app.models.entities import (
    AiLog,
    CourseClass,
    KrsChangeHistory,
    KrsDetail,
    Lecturer,
    Notification,
    OutboxEvent,
    Room,
    Student,
)
from app.schemas.schemas import AIApplyRequest, AIValidateRequest
from app.services.ai_rescheduler import AIReschedulingService
from app.services.krs_service import KrsService
from app.services.scheduling_service import SchedulingService

router = APIRouter(prefix="/api", tags=["Operations, AI, Outbox, Notifications & KRS"])
scheduling_service = SchedulingService()
ai_service = AIReschedulingService(scheduling_service=scheduling_service)


@router.get("/dashboard/summary", summary="Ringkasan statistik dashboard admin")
def dashboard_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    rooms_count = db.scalar(select(func.count(Room.id))) or 0
    lecturers_count = db.scalar(select(func.count(Lecturer.id))) or 0
    classes_count = db.scalar(select(func.count(CourseClass.id))) or 0
    students_count = db.scalar(select(func.count(Student.id))) or 0
    schedules = scheduling_service.list_schedules(db)
    conflicts = scheduling_service.detect_all_conflicts(db, method="sweep")
    benchmark = benchmark_conflict_detectors(schedules)

    impacted_krs_count = (
        db.scalar(
            select(func.count(KrsDetail.id)).where(KrsDetail.status != "ACTIVE")
        )
        or 0
    )
    total_krs_count = db.scalar(select(func.count(KrsDetail.id))) or 0
    unread_notif_count = (
        db.scalar(
            select(func.count(Notification.id)).where(Notification.is_read.is_(False))
        )
        or 0
    )
    total_notif_count = db.scalar(select(func.count(Notification.id))) or 0
    outbox_pending_count = (
        db.scalar(
            select(func.count(OutboxEvent.id)).where(
                OutboxEvent.status.in_(["PENDING", "FAILED"])
            )
        )
        or 0
    )
    outbox_processed_count = (
        db.scalar(
            select(func.count(OutboxEvent.id)).where(OutboxEvent.status == "PROCESSED")
        )
        or 0
    )

    return {
        "counts": {
            "rooms": rooms_count,
            "lecturers": lecturers_count,
            "classes": classes_count,
            "students": students_count,
            "schedules": len(schedules),
            "conflicts": len(conflicts),
            "impacted_krs": impacted_krs_count,
            "total_krs": total_krs_count,
            "unread_notifications": unread_notif_count,
            "total_notifications": total_notif_count,
            "outbox_pending": outbox_pending_count,
            "outbox_processed": outbox_processed_count,
        },
        "conflict_breakdown": {
            "room_conflict": sum(
                1 for c in conflicts if c.conflict_type == "room_conflict"
            ),
            "lecturer_conflict": sum(
                1 for c in conflicts if c.conflict_type == "lecturer_conflict"
            ),
            "time_overlap": sum(
                1 for c in conflicts if c.conflict_type == "time_overlap"
            ),
        },
        "benchmark": benchmark,
    }


# --- AI RESCHEDULING & SARING_SARAN ---
@router.post(
    "/ai/reschedule/{schedule_id}",
    summary="Minta 3 rekomendasi alternatif jadwal (Prompt Step 3) yang disaring oleh saring_saran",
)
def suggest_ai_reschedule(
    schedule_id: int, db: Session = Depends(get_db)
) -> dict[str, Any]:
    return ai_service.suggest_alternatives(db, schedule_id)


@router.post(
    "/ai/reschedule/{schedule_id}/validate",
    summary="Validasi kandidat rekomendasi AI secara eksplisit menggunakan saring_saran",
)
def validate_ai_recommendations(
    schedule_id: int, payload: AIValidateRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    return ai_service.validate_recommendations(db, schedule_id, payload.candidates)


@router.post(
    "/ai/reschedule/{schedule_id}/apply",
    summary="Terapkan alternatif valid melalui SchedulingService -> Outbox -> Observer -> KRSInvalidator",
)
def apply_ai_reschedule(
    schedule_id: int, payload: AIApplyRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    updated, notifications, impacted_krs = ai_service.apply_alternative(
        db,
        schedule_id,
        hari=payload.hari,
        jam_mulai=payload.jam_mulai,
        jam_selesai=payload.jam_selesai,
        ruangan=payload.ruangan,
        room_id=payload.room_id,
        reason=payload.reason,
    )
    return {
        "status": "APPLIED",
        "schedule": SchedulingService.serialize_schedule_snapshot(updated),
        "notifications_sent": len(notifications),
        "impacted_krs_count": impacted_krs,
    }


@router.get("/ai/logs", summary="Riwayat log permintaan dan hasil rekomendasi AI")
def list_ai_logs(
    limit: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(AiLog).order_by(AiLog.created_at.desc(), AiLog.id.desc()).limit(limit)
    ).all()
    return [
        {
            "id": r.id,
            "schedule_id": r.schedule_id,
            "provider": r.provider,
            "prompt_summary": r.prompt_summary,
            "raw_candidates": json.loads(r.raw_candidates_json),
            "validated_alternatives": json.loads(r.validated_alternatives_json),
            "rejected_candidates": json.loads(r.rejected_candidates_json)
            if r.rejected_candidates_json
            else [],
            "status": r.status,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


# --- OUTBOX PATTERN & DISPATCHER ---
@router.get("/outbox", summary="Daftar event pada tabel outbox_events beserta status pemrosesan")
def list_outbox_events(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    stmt = select(OutboxEvent).order_by(
        OutboxEvent.created_at.desc(), OutboxEvent.id.desc()
    )
    if status_filter:
        stmt = stmt.where(OutboxEvent.status == status_filter.upper())
    rows = db.scalars(stmt.limit(limit)).all()
    return {
        "total": len(rows),
        "events": [
            {
                "id": e.id,
                "event_type": e.event_type,
                "status": e.status,
                "idempotency_key": e.idempotency_key,
                "attempts": e.attempts,
                "last_error": e.last_error,
                "created_at": e.created_at.isoformat() if e.created_at else None,
                "processed_at": e.processed_at.isoformat() if e.processed_at else None,
            }
            for e in rows
        ],
    }


@router.post(
    "/outbox/dispatch",
    summary="Jalankan OutboxDispatcher untuk memproses event PENDING / retry FAILED",
)
def dispatch_pending_outbox(db: Session = Depends(get_db)) -> dict[str, Any]:
    results = scheduling_service.outbox_dispatcher.dispatch_pending(db)
    return {
        "dispatched_count": len(results),
        "results": results,
    }


# --- NOTIFICATIONS ---
@router.get("/notifications", summary="Daftar notifikasi Observer Pattern")
def list_notifications(
    role: str | None = Query(default=None),
    event_type: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = select(Notification).order_by(
        Notification.created_at.desc(), Notification.id.desc()
    )
    if role:
        stmt = stmt.where(Notification.recipient_role == role.upper())
    if event_type:
        stmt = stmt.where(Notification.event_type == event_type.upper())
    rows = db.scalars(stmt.limit(limit)).all()
    return [
        {
            "id": n.id,
            "event_type": n.event_type,
            "recipient_role": n.recipient_role,
            "recipient_id": n.recipient_id,
            "recipient_name": n.recipient_name,
            "recipient_contact": n.recipient_contact,
            "channel": n.channel,
            "delivery_status": n.delivery_status,
            "outbox_event_id": n.outbox_event_id,
            "title": n.title,
            "message": n.message,
            "schedule_id": n.schedule_id,
            "old_schedule": json.loads(n.old_schedule_json)
            if n.old_schedule_json
            else None,
            "new_schedule": json.loads(n.new_schedule_json)
            if n.new_schedule_json
            else None,
            "affected_parties": json.loads(n.affected_parties_json)
            if n.affected_parties_json
            else None,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat() if n.created_at else None,
        }
        for n in rows
    ]


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int, db: Session = Depends(get_db)
) -> dict[str, Any]:
    notif = db.get(Notification, notification_id)
    if notif is None:
        raise ResourceNotFoundError(
            f"Notifikasi dengan ID {notification_id} tidak ditemukan."
        )
    notif.is_read = True
    db.commit()
    return {"id": notif.id, "is_read": True}


@router.post("/notifications/read-all")
def mark_all_notifications_read(db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.scalars(
        select(Notification).where(Notification.is_read.is_(False))
    ).all()
    for n in rows:
        n.is_read = True
    db.commit()
    return {"updated": len(rows)}


# --- KRS INTEGRATION ---
@router.get(
    "/krs",
    summary="Daftar KRS mahasiswa (termasuk yang berstatus REVISION akibat perubahan jadwal)",
)
def list_krs(
    status_filter: str | None = Query(default=None, alias="status"),
    kelas_id: int | None = Query(default=None),
    student_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = select(KrsDetail).options(
        joinedload(KrsDetail.student),
        joinedload(KrsDetail.course_class),
    )
    if status_filter:
        stmt = stmt.where(KrsDetail.status == status_filter.upper())
    if kelas_id is not None:
        stmt = stmt.where(KrsDetail.kelas_id == kelas_id)
    if student_id is not None:
        stmt = stmt.where(KrsDetail.student_id == student_id)
    stmt = stmt.order_by(
        KrsDetail.status.desc(), KrsDetail.updated_at.desc(), KrsDetail.id.desc()
    )
    rows = db.scalars(stmt).all()
    return [
        {
            "id": k.id,
            "student_id": k.student_id,
            "student_nim": k.student.nim if k.student else None,
            "student_name": k.student.name if k.student else None,
            "student_email": k.student.email if k.student else None,
            "kelas_id": k.kelas_id,
            "class_code": k.course_class.code if k.course_class else None,
            "course_name": k.course_class.course_name if k.course_class else None,
            "academic_year": k.academic_year,
            "status": k.status,
            "invalidated_reason": k.invalidated_reason,
            "invalidated_at": k.invalidated_at.isoformat() if k.invalidated_at else None,
            "updated_at": k.updated_at.isoformat() if k.updated_at else None,
        }
        for k in rows
    ]


@router.get("/krs/history", summary="Riwayat perubahan status KRS termasuk actor (Actor.SYSTEM)")
def list_krs_history(
    limit: int = Query(default=50, ge=1, le=300),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = (
        select(KrsChangeHistory)
        .options(
            joinedload(KrsChangeHistory.krs_detail).joinedload(KrsDetail.student),
            joinedload(KrsChangeHistory.krs_detail).joinedload(KrsDetail.course_class),
        )
        .order_by(KrsChangeHistory.changed_at.desc(), KrsChangeHistory.id.desc())
        .limit(limit)
    )
    rows = db.scalars(stmt).all()
    return [
        {
            "id": h.id,
            "krs_detail_id": h.krs_detail_id,
            "schedule_id": h.schedule_id,
            "student_nim": h.krs_detail.student.nim
            if h.krs_detail and h.krs_detail.student
            else None,
            "student_name": h.krs_detail.student.name
            if h.krs_detail and h.krs_detail.student
            else None,
            "kelas_id": h.krs_detail.kelas_id if h.krs_detail else None,
            "course_name": h.krs_detail.course_class.course_name
            if h.krs_detail and h.krs_detail.course_class
            else None,
            "event_type": h.event_type,
            "previous_status": h.previous_status,
            "new_status": h.new_status,
            "actor": h.actor,
            "reason": h.reason,
            "old_schedule": json.loads(h.old_schedule_snapshot)
            if h.old_schedule_snapshot
            else None,
            "new_schedule": json.loads(h.new_schedule_snapshot)
            if h.new_schedule_snapshot
            else None,
            "changed_at": h.changed_at.isoformat() if h.changed_at else None,
        }
        for h in rows
    ]


@router.post(
    "/krs/{krs_detail_id}/revalidate",
    summary="Konfirmasi ulang KRS berstatus REVISION menjadi ACTIVE (Actor.ADMIN)",
)
def revalidate_krs(
    krs_detail_id: int, db: Session = Depends(get_db)
) -> dict[str, Any]:
    krs = KrsService.revalidate_krs(db, krs_detail_id)
    return {
        "id": krs.id,
        "status": krs.status,
        "message": "KRS berhasil diverifikasi ulang menjadi ACTIVE.",
    }
