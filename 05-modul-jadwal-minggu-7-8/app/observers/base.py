"""Observer Pattern Base Contracts: ScheduleEvent, ScheduleObserver, ScheduleSubject, NotificationManager."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from sqlalchemy.orm import Session

from app.observers.channels import NotificationChannel, resolve_channel

_observer_logger = logging.getLogger("scheduling.observers")


@dataclass
class ScheduleEvent:
    """Payload dispatched to all attached observers whenever a schedule changes."""

    event_type: str  # SCHEDULE_CREATED | SCHEDULE_CHANGED | SCHEDULE_DELETED
    schedule_id: int | None
    old_schedule: dict[str, Any] | None = None
    new_schedule: dict[str, Any] | None = None
    affected_students: list[dict[str, Any]] = field(default_factory=list)
    affected_lecturers: list[dict[str, Any]] = field(default_factory=list)
    reason: str = ""
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    outbox_event_id: int | None = None
    idempotency_key: str | None = None

    def affected_parties_summary(self) -> dict[str, Any]:
        return {
            "students_count": len(self.affected_students),
            "student_nims": [s.get("nim") for s in self.affected_students],
            "lecturers": [l.get("name") for l in self.affected_lecturers],
            "admin": ["Admin Akademik"],
        }

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ScheduleEvent:
        return cls(
            event_type=data["event_type"],
            schedule_id=data.get("schedule_id"),
            old_schedule=data.get("old_schedule"),
            new_schedule=data.get("new_schedule"),
            affected_students=data.get("affected_students", []),
            affected_lecturers=data.get("affected_lecturers", []),
            reason=data.get("reason", ""),
            timestamp=data.get("timestamp", datetime.now(timezone.utc).isoformat()),
            outbox_event_id=data.get("outbox_event_id"),
            idempotency_key=data.get("idempotency_key"),
        )


class ScheduleObserver(ABC):
    """Abstract Subscriber interface."""

    @abstractmethod
    def update(
        self, event: ScheduleEvent, db: Session | None = None
    ) -> list[dict[str, Any]]:
        """Handle a schedule event and return generated notification records."""


class ScheduleSubject:
    """Publisher / Subject managing subscribers and dispatching schedule events.

    Implements per-observer try/except isolation so an error in one observer
    never prevents other observers from receiving notifications.
    """

    def __init__(self) -> None:
        self._observers: list[ScheduleObserver] = []
        self.last_errors: list[dict[str, Any]] = []

    @property
    def observers(self) -> tuple[ScheduleObserver, ...]:
        return tuple(self._observers)

    def attach(self, observer: ScheduleObserver) -> None:
        if observer not in self._observers:
            self._observers.append(observer)

    def detach(self, observer: ScheduleObserver) -> None:
        if observer in self._observers:
            self._observers.remove(observer)

    def notify(
        self,
        event_type: str,
        schedule_data: ScheduleEvent | dict[str, Any],
        db: Session | None = None,
        *,
        raise_on_error: bool = False,
    ) -> list[dict[str, Any]]:
        """Notify every attached observer with per-observer exception isolation."""
        if isinstance(schedule_data, ScheduleEvent):
            event = schedule_data
            if event.event_type != event_type:
                event.event_type = event_type
        else:
            event = ScheduleEvent(
                event_type=event_type,
                schedule_id=schedule_data.get("schedule_id"),
                old_schedule=schedule_data.get("old_schedule"),
                new_schedule=schedule_data.get("new_schedule"),
                affected_students=schedule_data.get("affected_students", []),
                affected_lecturers=schedule_data.get("affected_lecturers", []),
                reason=schedule_data.get("reason", ""),
                timestamp=schedule_data.get(
                    "timestamp", datetime.now(timezone.utc).isoformat()
                ),
                outbox_event_id=schedule_data.get("outbox_event_id"),
                idempotency_key=schedule_data.get("idempotency_key"),
            )

        dispatched: list[dict[str, Any]] = []
        self.last_errors = []
        for observer in list(self._observers):
            try:
                records = observer.update(event, db=db)
                if records:
                    dispatched.extend(records)
            except Exception as exc:
                err_info = {
                    "observer": observer.__class__.__name__,
                    "event_type": event.event_type,
                    "error": str(exc),
                }
                self.last_errors.append(err_info)
                _observer_logger.exception(
                    "Observer %s gagal memproses event %s: %s",
                    observer.__class__.__name__,
                    event.event_type,
                    exc,
                )
                if raise_on_error:
                    raise
        return dispatched


class NotificationManager(ScheduleSubject):
    """Coordinates swappable notification channels (Email/SMS/Push) and attached Observers."""

    def __init__(self) -> None:
        super().__init__()
        self._channels: dict[str, NotificationChannel] = {
            "EMAIL": resolve_channel("EMAIL"),
            "SMS": resolve_channel("SMS"),
            "PUSH": resolve_channel("PUSH"),
        }

    def register_channel(self, name: str, channel: NotificationChannel) -> None:
        """Swap or register a notification channel implementation at runtime."""
        self._channels[name.upper()] = channel

    def get_channel(self, name: str) -> NotificationChannel:
        return self._channels.get(name.upper(), resolve_channel(name))

    def swap_observer_channel(
        self, observer_cls: type[ScheduleObserver], new_channel: str | NotificationChannel
    ) -> None:
        """Swap the delivery channel on all attached observers of `observer_cls`."""
        resolved = resolve_channel(new_channel)
        for obs in self._observers:
            if isinstance(obs, observer_cls) and hasattr(obs, "set_channel"):
                obs.set_channel(resolved)
