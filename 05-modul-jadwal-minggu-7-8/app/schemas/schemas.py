"""Pydantic v2 schemas with strict field validation."""

from __future__ import annotations

import re
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator

TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


# --- Rooms ---
class RoomCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=30)
    name: str = Field(..., min_length=2, max_length=120)
    building: str = Field(default="Gedung A", max_length=80)
    capacity: int = Field(..., gt=0, le=500)
    room_type: str = Field(default="Teori", max_length=50)
    facilities: str | None = None


class RoomUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=30)
    name: str | None = Field(default=None, min_length=2, max_length=120)
    building: str | None = Field(default=None, max_length=80)
    capacity: int | None = Field(default=None, gt=0, le=500)
    room_type: str | None = Field(default=None, max_length=50)
    facilities: str | None = None


class RoomOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    building: str
    capacity: int
    room_type: str
    facilities: str | None = None
    created_at: datetime | None = None


# --- Lecturers ---
class LecturerCreate(BaseModel):
    nidn: str = Field(..., min_length=4, max_length=30)
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    department: str = Field(default="Teknik Informatika", max_length=100)


class LecturerUpdate(BaseModel):
    nidn: str | None = Field(default=None, min_length=4, max_length=30)
    name: str | None = Field(default=None, min_length=2, max_length=120)
    email: str | None = Field(default=None, min_length=5, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    department: str | None = Field(default=None, max_length=100)


class LecturerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nidn: str
    name: str
    email: str
    phone: str | None = None
    department: str
    created_at: datetime | None = None


# --- Classes ---
class ClassCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=30)
    course_code: str = Field(..., min_length=2, max_length=30)
    course_name: str = Field(..., min_length=2, max_length=150)
    class_name: str = Field(default="A", min_length=1, max_length=30)
    sks: int = Field(default=3, gt=0, le=8)
    semester: int = Field(default=1, ge=1, le=14)
    enrolled_students: int = Field(default=0, ge=0, le=500)
    lecturer_id: int | None = None


class ClassUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=30)
    course_code: str | None = Field(default=None, min_length=2, max_length=30)
    course_name: str | None = Field(default=None, min_length=2, max_length=150)
    class_name: str | None = Field(default=None, min_length=1, max_length=30)
    sks: int | None = Field(default=None, gt=0, le=8)
    semester: int | None = Field(default=None, ge=1, le=14)
    enrolled_students: int | None = Field(default=None, ge=0, le=500)
    lecturer_id: int | None = None


class ClassOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    course_code: str
    course_name: str
    class_name: str
    sks: int
    semester: int
    enrolled_students: int
    lecturer_id: int | None = None
    lecturer_name: str | None = None
    created_at: datetime | None = None


# --- Students ---
class StudentCreate(BaseModel):
    nim: str = Field(..., min_length=4, max_length=30)
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=150)
    phone: str | None = None
    major: str = Field(default="Teknik Informatika", max_length=100)
    semester: int = Field(default=3, ge=1, le=14)


class StudentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nim: str
    name: str
    email: str
    phone: str | None = None
    major: str
    semester: int


# --- Schedules ---
class ScheduleCreate(BaseModel):
    day: str = Field(..., min_length=3, max_length=20)
    start_time: str = Field(..., description="Format HH:MM, contoh 08:00")
    end_time: str = Field(..., description="Format HH:MM, contoh 10:00")
    room_id: int = Field(..., gt=0)
    lecturer_id: int = Field(..., gt=0)
    class_id: int = Field(..., gt=0)
    notes: str | None = None

    @field_validator("start_time", "end_time")
    @classmethod
    def check_time_format(cls, v: str) -> str:
        if not TIME_PATTERN.match(v.strip()):
            raise ValueError("Format waktu harus HH:MM (00:00 sampai 23:59)")
        return v.strip()


class ScheduleUpdate(BaseModel):
    day: str | None = Field(default=None, min_length=3, max_length=20)
    start_time: str | None = None
    end_time: str | None = None
    room_id: int | None = Field(default=None, gt=0)
    lecturer_id: int | None = Field(default=None, gt=0)
    class_id: int | None = Field(default=None, gt=0)
    notes: str | None = None
    reason: str | None = None

    @field_validator("start_time", "end_time")
    @classmethod
    def check_time_format(cls, v: str | None) -> str | None:
        if v is None:
            return None
        if not TIME_PATTERN.match(v.strip()):
            raise ValueError("Format waktu harus HH:MM (00:00 sampai 23:59)")
        return v.strip()


class ScheduleOut(BaseModel):
    id: int
    day: str
    start_time: str
    end_time: str
    room_id: int
    room_code: str | None = None
    room_name: str | None = None
    room_capacity: int | None = None
    lecturer_id: int
    lecturer_name: str | None = None
    class_id: int
    class_code: str | None = None
    class_name: str | None = None
    course_name: str | None = None
    enrolled_students: int = 0
    status: str = "ACTIVE"
    notes: str | None = None
    notifications_sent: int | None = None
    impacted_krs_count: int | None = None


class AIApplyRequest(BaseModel):
    hari: str
    jam_mulai: str
    jam_selesai: str
    ruangan: str | None = None
    room_id: int | None = None
    reason: str = "Penerapan rekomendasi AI Rescheduling"


class AIValidateRequest(BaseModel):
    candidates: list[dict]

