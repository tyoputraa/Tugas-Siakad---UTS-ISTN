"""Observer Pattern package (Publisher/Subject, Swappable Channels, NotificationManager, Concrete Observers)."""

from app.observers.base import (
    NotificationManager,
    ScheduleEvent,
    ScheduleObserver,
    ScheduleSubject,
)
from app.observers.channels import (
    EmailChannel,
    NotificationChannel,
    PushChannel,
    SmsChannel,
    resolve_channel,
)
from app.observers.concrete import (
    AdminObserver,
    LecturerObserver,
    StudentObserver,
    build_default_notification_manager,
)

__all__ = [
    "ScheduleEvent",
    "ScheduleObserver",
    "ScheduleSubject",
    "NotificationManager",
    "NotificationChannel",
    "EmailChannel",
    "SmsChannel",
    "PushChannel",
    "resolve_channel",
    "StudentObserver",
    "LecturerObserver",
    "AdminObserver",
    "build_default_notification_manager",
]
