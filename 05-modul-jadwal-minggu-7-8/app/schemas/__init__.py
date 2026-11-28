"""Pydantic v2 request and response schemas."""

from app.schemas.schemas import (
    AIApplyRequest,
    AIValidateRequest,
    ClassCreate,
    ClassOut,
    ClassUpdate,
    LecturerCreate,
    LecturerOut,
    LecturerUpdate,
    RoomCreate,
    RoomOut,
    RoomUpdate,
    ScheduleCreate,
    ScheduleOut,
    ScheduleUpdate,
    StudentCreate,
    StudentOut,
)

__all__ = [
    "RoomCreate",
    "RoomUpdate",
    "RoomOut",
    "LecturerCreate",
    "LecturerUpdate",
    "LecturerOut",
    "ClassCreate",
    "ClassUpdate",
    "ClassOut",
    "StudentCreate",
    "StudentOut",
    "ScheduleCreate",
    "ScheduleUpdate",
    "ScheduleOut",
    "AIApplyRequest",
    "AIValidateRequest",
]
