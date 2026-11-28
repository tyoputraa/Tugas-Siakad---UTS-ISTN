"""Schema Pydantic v2 untuk validasi request dan serialisasi response API."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.core.academic_rules import normalize_letter_grade, validate_attendance


# ---------------- Auth ----------------

class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=50)
    password: str = Field(..., min_length=3, max_length=128)


class UserOut(BaseModel):
    id: int
    username: str
    full_name: str
    nidn: Optional[str] = None
    email: str
    role: str


# ---------------- Student ----------------

class StudentCreate(BaseModel):
    nim: str = Field(..., min_length=4, max_length=25)
    name: str = Field(..., min_length=2, max_length=120)
    program_studi: str = Field(..., min_length=2, max_length=100)
    angkatan: int = Field(..., ge=2000, le=2035)
    email: Optional[str] = Field(default=None, max_length=120)
    status: str = Field(default="Aktif", max_length=20)

    @field_validator("nim", "name", "program_studi", "status")
    @classmethod
    def strip_text(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field tidak boleh kosong.")
        return cleaned


class StudentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    program_studi: Optional[str] = Field(default=None, min_length=2, max_length=100)
    angkatan: Optional[int] = Field(default=None, ge=2000, le=2035)
    email: Optional[str] = Field(default=None, max_length=120)
    status: Optional[str] = Field(default=None, max_length=20)


# ---------------- Course ----------------

class CourseCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=20)
    name: str = Field(..., min_length=2, max_length=150)
    sks: int = Field(..., ge=1, le=6)
    recommended_semester: Optional[int] = Field(default=None, ge=1, le=8)
    lecturer_name: Optional[str] = Field(default=None, max_length=120)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, v: str) -> str:
        cleaned = v.strip().upper()
        if not cleaned:
            raise ValueError("Kode mata kuliah tidak boleh kosong.")
        return cleaned

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Nama mata kuliah tidak boleh kosong.")
        return cleaned


class CourseUpdate(BaseModel):
    code: Optional[str] = Field(default=None, min_length=2, max_length=20)
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    sks: Optional[int] = Field(default=None, ge=1, le=6)
    recommended_semester: Optional[int] = Field(default=None, ge=1, le=8)
    lecturer_name: Optional[str] = Field(default=None, max_length=120)


# ---------------- Semester ----------------

class SemesterCreate(BaseModel):
    code: str = Field(..., min_length=3, max_length=20)
    name: str = Field(..., min_length=3, max_length=80)
    academic_year: str = Field(..., min_length=4, max_length=20)
    term: str = Field(..., min_length=3, max_length=20)
    semester_order: int = Field(..., ge=1, le=20)
    is_active: bool = False


# ---------------- Grade ----------------

class GradeCreate(BaseModel):
    nim: str = Field(..., min_length=4, max_length=25, description="NIM Mahasiswa")
    course_id: int = Field(..., ge=1, description="ID Mata Kuliah")
    semester_id: int = Field(..., ge=1, description="ID Semester")
    letter_grade: str = Field(..., description="Nilai huruf: A, B, C, D, atau E")
    attendance_pct: float = Field(..., description="Persentase presensi (minimal 75%)")
    input_by: Optional[str] = Field(default=None, max_length=120)

    @field_validator("nim")
    @classmethod
    def clean_nim(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("NIM mahasiswa wajib diisi.")
        return cleaned

    @field_validator("letter_grade")
    @classmethod
    def check_letter_grade(cls, v: str) -> str:
        return normalize_letter_grade(v)

    @field_validator("attendance_pct")
    @classmethod
    def check_attendance(cls, v: float) -> float:
        return validate_attendance(v)


class GradeUpdate(BaseModel):
    letter_grade: str = Field(..., description="Nilai huruf baru: A, B, C, D, atau E")
    attendance_pct: Optional[float] = Field(
        default=None, description="Persentase presensi (minimal 75%)"
    )
    reason: str = Field(
        ...,
        min_length=3,
        max_length=500,
        description="Alasan perubahan nilai (wajib untuk audit trail)",
    )
    changed_by: Optional[str] = Field(default=None, max_length=120)

    @field_validator("letter_grade")
    @classmethod
    def check_letter_grade(cls, v: str) -> str:
        return normalize_letter_grade(v)

    @field_validator("attendance_pct")
    @classmethod
    def check_attendance(cls, v: Optional[float]) -> Optional[float]:
        if v is None:
            return None
        return validate_attendance(v)

    @field_validator("reason")
    @classmethod
    def check_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("Alasan perubahan nilai wajib diisi minimal 3 karakter.")
        return cleaned


class GradeHistoryOut(BaseModel):
    id: int
    grade_id: int
    nim: str
    student_name: str
    program_studi: str
    course_code: str
    course_name: str
    sks: int
    semester_code: str
    semester_name: str
    old_value: Optional[str]
    new_value: str
    changed_by: str
    changed_at: datetime | str
    reason: str
