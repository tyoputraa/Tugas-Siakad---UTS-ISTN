"""SQLAlchemy ORM Models for the Academic Scheduling System."""

from app.models.entities import (
    AiLog,
    CourseClass,
    KrsChangeHistory,
    KrsDetail,
    Lecturer,
    Notification,
    OutboxEvent,
    Room,
    Schedule,
    Student,
)

__all__ = [
    "Room",
    "Lecturer",
    "CourseClass",
    "Student",
    "Schedule",
    "KrsDetail",
    "KrsChangeHistory",
    "Notification",
    "OutboxEvent",
    "AiLog",
]
