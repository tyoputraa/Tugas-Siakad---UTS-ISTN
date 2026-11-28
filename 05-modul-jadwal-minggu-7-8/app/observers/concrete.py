"""Concrete Observers (StudentObserver, LecturerObserver, AdminObserver) with swappable Email/SMS/Push channels."""

from __future__ import annotations

import json
from typing import Any
from sqlalchemy.orm import Session

from app.models.entities import Notification
from app.observers.base import NotificationManager, ScheduleEvent, ScheduleObserver
from app.observers.channels import (
    EmailChannel,
    NotificationChannel,
    PushChannel,
    SmsChannel,
    resolve_channel,
)


def _format_schedule_brief(snap: dict[str, Any] | None) -> str:
    if not snap:
        return "-"
    course = (
        snap.get("course_name")
        or snap.get("class_name")
        or f"Kelas #{snap.get('class_id', '?')}"
    )
    day = snap.get("day", "?")
    st = snap.get("start_time", "?")
    et = snap.get("end_time", "?")
    room = snap.get("room_name") or f"Ruang #{snap.get('room_id', '?')}"
    lecturer = snap.get("lecturer_name") or f"Dosen #{snap.get('lecturer_id', '?')}"
    return f"{course} | {day} {st}-{et} | {room} | {lecturer}"


def _send_and_persist(
    db: Session | None,
    event: ScheduleEvent,
    channel_impl: NotificationChannel,
    recipient_role: str,
    recipient_id: int | None,
    recipient_name: str,
    recipient_contact: str | None,
    title: str,
    message: str,
) -> dict[str, Any]:
    old_json = (
        json.dumps(event.old_schedule, ensure_ascii=False)
        if event.old_schedule
        else None
    )
    new_json = (
        json.dumps(event.new_schedule, ensure_ascii=False)
        if event.new_schedule
        else None
    )
    affected_json = json.dumps(event.affected_parties_summary(), ensure_ascii=False)

    receipt = channel_impl.send(
        recipient_name=recipient_name,
        recipient_contact=recipient_contact,
        recipient_role=recipient_role,
        title=title,
        message=message,
        metadata={
            "event_type": event.event_type,
            "schedule_id": event.schedule_id,
            "outbox_event_id": event.outbox_event_id,
            "idempotency_key": event.idempotency_key,
            "old_schedule": event.old_schedule,
            "new_schedule": event.new_schedule,
            "affected_parties": event.affected_parties_summary(),
            "timestamp": event.timestamp,
        },
    )
    delivery_status = receipt.get("delivery_status", "SENT")
    channel_name = receipt.get("channel", channel_impl.channel_name)

    notif_id = None
    if db is not None:
        notif = Notification(
            event_type=event.event_type,
            recipient_role=recipient_role,
            recipient_id=recipient_id,
            recipient_name=recipient_name,
            recipient_contact=recipient_contact,
            channel=channel_name,
            title=title,
            message=message,
            schedule_id=event.schedule_id,
            old_schedule_json=old_json,
            new_schedule_json=new_json,
            affected_parties_json=affected_json,
            delivery_status=delivery_status,
            outbox_event_id=event.outbox_event_id,
            is_read=False,
        )
        db.add(notif)
        db.flush()
        notif_id = notif.id

    return {
        "id": notif_id,
        "event_type": event.event_type,
        "recipient_role": recipient_role,
        "recipient_id": recipient_id,
        "recipient_name": recipient_name,
        "recipient_contact": recipient_contact,
        "channel": channel_name,
        "delivery_status": delivery_status,
        "outbox_event_id": event.outbox_event_id,
        "title": title,
        "message": message,
        "schedule_id": event.schedule_id,
        "old_schedule": event.old_schedule,
        "new_schedule": event.new_schedule,
        "timestamp": event.timestamp,
    }


class _ChannelAwareObserver(ScheduleObserver):
    """Base observer supporting runtime swappable NotificationChannel."""

    def __init__(self, channel: str | NotificationChannel) -> None:
        self._channel_impl: NotificationChannel = resolve_channel(channel)
        self.received_events: list[ScheduleEvent] = []

    @property
    def channel(self) -> str:
        return self._channel_impl.channel_name

    def set_channel(self, channel: str | NotificationChannel) -> None:
        self._channel_impl = resolve_channel(channel)


class StudentObserver(_ChannelAwareObserver):
    """Notifies all students enrolled in the affected class (default channel: EMAIL)."""

    def __init__(self, channel: str | NotificationChannel = "EMAIL") -> None:
        super().__init__(channel if not isinstance(channel, str) else resolve_channel(channel))

    def update(
        self, event: ScheduleEvent, db: Session | None = None
    ) -> list[dict[str, Any]]:
        self.received_events.append(event)
        records: list[dict[str, Any]] = []
        before_str = _format_schedule_brief(event.old_schedule)
        after_str = _format_schedule_brief(event.new_schedule)

        for student in event.affected_students:
            if event.event_type == "SCHEDULE_CREATED":
                title = "[Mahasiswa] Jadwal Kuliah Baru Diterbitkan"
                msg = (
                    f"Halo {student['name']} ({student.get('nim', '-')}), jadwal baru telah dibuat: "
                    f"{after_str}. Waktu perubahan: {event.timestamp}."
                )
            elif event.event_type == "SCHEDULE_DELETED":
                title = "[Mahasiswa] Jadwal Kuliah Dihapus - Status KRS: REVISION"
                msg = (
                    f"Halo {student['name']} ({student.get('nim', '-')}), jadwal sebelumnya ({before_str}) "
                    f"telah dihapus. Status KRS Anda otomatis diubah menjadi REVISION oleh SISTEM. "
                    f"Waktu: {event.timestamp}."
                )
            else:
                title = "[Mahasiswa] Perubahan Jadwal Kuliah - Status KRS: REVISION"
                msg = (
                    f"Halo {student['name']} ({student.get('nim', '-')}), terjadi perubahan jadwal. "
                    f"Sebelum: {before_str} -> Sesudah: {after_str}. "
                    f"Status KRS Anda otomatis diubah menjadi REVISION oleh SISTEM. "
                    f"Waktu: {event.timestamp}."
                )

            records.append(
                _send_and_persist(
                    db=db,
                    event=event,
                    channel_impl=self._channel_impl,
                    recipient_role="STUDENT",
                    recipient_id=student.get("id"),
                    recipient_name=student["name"],
                    recipient_contact=student.get("email"),
                    title=title,
                    message=msg,
                )
            )
        return records


class LecturerObserver(_ChannelAwareObserver):
    """Notifies affected lecturer(s) (default channel: SMS)."""

    def __init__(self, channel: str | NotificationChannel = "SMS") -> None:
        super().__init__(channel if not isinstance(channel, str) else resolve_channel(channel))

    def update(
        self, event: ScheduleEvent, db: Session | None = None
    ) -> list[dict[str, Any]]:
        self.received_events.append(event)
        records: list[dict[str, Any]] = []
        before_str = _format_schedule_brief(event.old_schedule)
        after_str = _format_schedule_brief(event.new_schedule)

        seen_ids: set[Any] = set()
        for lecturer in event.affected_lecturers:
            lid = lecturer.get("id")
            if lid in seen_ids:
                continue
            seen_ids.add(lid)

            if event.event_type == "SCHEDULE_CREATED":
                title = "[Dosen] Penugasan Jadwal Mengajar Baru"
                msg = (
                    f"Yth. {lecturer['name']}, Anda dijadwalkan mengajar: {after_str}. "
                    f"Waktu: {event.timestamp}."
                )
            elif event.event_type == "SCHEDULE_DELETED":
                title = "[Dosen] Jadwal Mengajar Dibatalkan/Dihapus"
                msg = (
                    f"Yth. {lecturer['name']}, jadwal mengajar ({before_str}) telah dihapus. "
                    f"Waktu: {event.timestamp}."
                )
            else:
                title = "[Dosen] Pembaruan Jadwal Mengajar"
                msg = (
                    f"Yth. {lecturer['name']}, jadwal mengajar mengalami perubahan. "
                    f"Sebelum: {before_str} -> Sesudah: {after_str}. Waktu: {event.timestamp}."
                )

            records.append(
                _send_and_persist(
                    db=db,
                    event=event,
                    channel_impl=self._channel_impl,
                    recipient_role="LECTURER",
                    recipient_id=lid,
                    recipient_name=lecturer["name"],
                    recipient_contact=lecturer.get("phone") or lecturer.get("email"),
                    title=title,
                    message=msg,
                )
            )
        return records


class AdminObserver(_ChannelAwareObserver):
    """Notifies Academic Admin for audit & conflict oversight (default channel: PUSH)."""

    def __init__(self, channel: str | NotificationChannel = "PUSH") -> None:
        super().__init__(channel if not isinstance(channel, str) else resolve_channel(channel))

    def update(
        self, event: ScheduleEvent, db: Session | None = None
    ) -> list[dict[str, Any]]:
        self.received_events.append(event)
        before_str = _format_schedule_brief(event.old_schedule)
        after_str = _format_schedule_brief(event.new_schedule)
        student_cnt = len(event.affected_students)

        title = f"[Admin Akademik] Event {event.event_type} (Jadwal #{event.schedule_id or '-'})"
        msg = (
            f"Event: {event.event_type}. Sebelum: {before_str} | Sesudah: {after_str}. "
            f"Mahasiswa terdampak: {student_cnt}. Alasan: {event.reason or 'Pembaruan jadwal'}. "
            f"Waktu: {event.timestamp}."
        )

        return [
            _send_and_persist(
                db=db,
                event=event,
                channel_impl=self._channel_impl,
                recipient_role="ADMIN",
                recipient_id=0,
                recipient_name="Admin Akademik",
                recipient_contact="admin.akademik@kampus.ac.id",
                title=title,
                message=msg,
            )
        ]


def build_default_notification_manager() -> NotificationManager:
    """Factory attaching StudentObserver (Email), LecturerObserver (SMS), and AdminObserver (Push)."""
    manager = NotificationManager()
    manager.attach(StudentObserver(channel=EmailChannel()))
    manager.attach(LecturerObserver(channel=SmsChannel()))
    manager.attach(AdminObserver(channel=PushChannel()))
    return manager
