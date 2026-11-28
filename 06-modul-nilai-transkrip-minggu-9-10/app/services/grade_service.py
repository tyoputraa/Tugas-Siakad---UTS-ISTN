"""Service layer untuk manajemen nilai, aturan bisnis, audit trail, dan ringkasan dashboard."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.academic_rules import (
    VALID_LETTER_GRADES,
    get_graduation_predicate,
    get_predicate_badge,
    is_passing_numeric,
    letter_to_numeric,
    normalize_letter_grade,
    validate_attendance,
)
from app.db.models import Course, Grade, GradeHistory, Semester, Student
from app.schemas.schemas import GradeCreate, GradeUpdate
from app.services.gpa_calculator import sync_student_gpa


class DomainValidationError(ValueError):
    """Error validasi aturan bisnis akademik."""


class DuplicateResourceError(ValueError):
    """Error duplikasi data (unique constraint)."""


class ResourceNotFoundError(LookupError):
    """Error ketika entitas tidak ditemukan di database."""


def serialize_grade(grade: Grade) -> Dict[str, Any]:
    """Serialisasi objek Grade lengkap dengan relasi ke dict JSON-ready."""
    sks = int(grade.course.sks)
    numeric = round(float(grade.numeric_grade), 2)
    return {
        "id": grade.id,
        "student_id": grade.student_id,
        "nim": grade.student.nim,
        "student_name": grade.student.name,
        "program_studi": grade.student.program_studi,
        "student_ipk": round(float(grade.student.ipk), 2),
        "course_id": grade.course_id,
        "course_code": grade.course.code,
        "course_name": grade.course.name,
        "sks": sks,
        "semester_id": grade.semester_id,
        "semester_code": grade.semester.code,
        "semester_name": grade.semester.name,
        "letter_grade": grade.letter_grade,
        "numeric_grade": numeric,
        "mutu": round(sks * numeric, 2),
        "attendance_pct": round(float(grade.attendance_pct), 2),
        "is_passed": is_passing_numeric(numeric),
        "input_by": grade.input_by,
        "last_changed_by": grade.last_changed_by,
        "last_change_reason": grade.last_change_reason,
        "created_at": grade.created_at.strftime("%Y-%m-%d %H:%M:%S")
        if isinstance(grade.created_at, datetime)
        else str(grade.created_at),
        "updated_at": grade.updated_at.strftime("%Y-%m-%d %H:%M:%S")
        if isinstance(grade.updated_at, datetime)
        else str(grade.updated_at),
    }


def create_grade(db: Session, payload: GradeCreate, actor_name: str) -> Dict[str, Any]:
    """Input nilai baru dengan validasi presensi >= 75%, konversi nilai, dan auto-update IPK."""
    student = db.execute(
        select(Student).where(Student.nim == payload.nim.strip())
    ).scalar_one_or_none()
    if not student:
        raise ResourceNotFoundError(
            f"Mahasiswa dengan NIM '{payload.nim}' tidak ditemukan."
        )

    course = db.get(Course, payload.course_id)
    if not course:
        raise ResourceNotFoundError(
            f"Mata kuliah dengan ID {payload.course_id} tidak ditemukan."
        )

    semester = db.get(Semester, payload.semester_id)
    if not semester:
        raise ResourceNotFoundError(
            f"Semester dengan ID {payload.semester_id} tidak ditemukan."
        )

    # Validasi aturan bisnis secara ketat di backend
    try:
        attendance = validate_attendance(payload.attendance_pct)
        letter = normalize_letter_grade(payload.letter_grade)
    except ValueError as exc:
        raise DomainValidationError(str(exc)) from exc

    numeric = letter_to_numeric(letter)

    # Cek duplikasi untuk (student, course, semester) yang sama
    existing = db.execute(
        select(Grade).where(
            Grade.student_id == student.id,
            Grade.course_id == course.id,
            Grade.semester_id == semester.id,
        )
    ).scalar_one_or_none()
    if existing:
        raise DuplicateResourceError(
            f"Nilai untuk {student.name} ({student.nim}) pada mata kuliah "
            f"{course.code} - {course.name} di semester {semester.name} sudah ada. "
            f"Silakan gunakan fitur Edit Nilai di halaman Daftar Nilai untuk mengubahnya."
        )

    grade = Grade(
        student_id=student.id,
        course_id=course.id,
        semester_id=semester.id,
        letter_grade=letter,
        numeric_grade=numeric,
        attendance_pct=attendance,
        input_by=(payload.input_by or actor_name or "Dosen").strip(),
    )
    db.add(grade)
    try:
        db.flush()
        new_ipk, new_sks = sync_student_gpa(db, student.id)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainValidationError(
            "Gagal menyimpan nilai karena melanggar batasan integritas database."
        ) from exc

    grade = db.execute(
        select(Grade)
        .options(
            joinedload(Grade.student),
            joinedload(Grade.course),
            joinedload(Grade.semester),
        )
        .where(Grade.id == grade.id)
    ).scalar_one()

    result = serialize_grade(grade)
    result["updated_student_ipk"] = new_ipk
    result["updated_student_sks"] = new_sks
    return result


def update_grade(
    db: Session, grade_id: int, payload: GradeUpdate, actor_name: str
) -> Dict[str, Any]:
    """Edit nilai yang sudah ada.

    SQLite trigger `trg_grades_after_update` otomatis mencatat old_value, new_value,
    changed_by, changed_at, dan reason ke tabel `grade_history` dalam transaksi yang sama,
    lalu IPK mahasiswa diperbarui secara otomatis.
    """
    grade = db.execute(
        select(Grade)
        .options(
            joinedload(Grade.student),
            joinedload(Grade.course),
            joinedload(Grade.semester),
        )
        .where(Grade.id == grade_id)
    ).scalar_one_or_none()
    if not grade:
        raise ResourceNotFoundError(f"Data nilai dengan ID {grade_id} tidak ditemukan.")

    try:
        new_letter = normalize_letter_grade(payload.letter_grade)
        new_attendance = (
            validate_attendance(payload.attendance_pct)
            if payload.attendance_pct is not None
            else grade.attendance_pct
        )
    except ValueError as exc:
        raise DomainValidationError(str(exc)) from exc

    new_numeric = letter_to_numeric(new_letter)
    reason = payload.reason.strip()
    if len(reason) < 3:
        raise DomainValidationError(
            "Alasan perubahan nilai wajib diisi minimal 3 karakter untuk audit trail."
        )

    if new_letter == grade.letter_grade and round(new_attendance, 2) == round(
        grade.attendance_pct, 2
    ):
        raise DomainValidationError(
            "Tidak ada perubahan nilai huruf maupun presensi yang disimpan."
        )

    changer = (payload.changed_by or actor_name or "Dosen").strip()
    old_letter = grade.letter_grade
    old_numeric = grade.numeric_grade
    old_attendance = grade.attendance_pct

    grade.letter_grade = new_letter
    grade.numeric_grade = new_numeric
    grade.attendance_pct = new_attendance
    grade.last_changed_by = changer
    grade.last_change_reason = reason
    grade.updated_at = datetime.now().replace(microsecond=0)

    try:
        db.flush()  # Trigger SQLite `trg_grades_after_update` mengeksekusi INSERT ke grade_history!

        # Fallback aman jika dijalankan pada database non-SQLite tanpa trigger
        if db.bind is not None and db.bind.dialect.name != "sqlite":
            if old_letter != new_letter or old_numeric != new_numeric:
                old_val = f"{old_letter} ({old_numeric:.2f})"
                new_val = f"{new_letter} ({new_numeric:.2f})"
            else:
                old_val = f"{old_letter} (Presensi {old_attendance:.1f}%)"
                new_val = f"{new_letter} (Presensi {new_attendance:.1f}%)"
            db.add(
                GradeHistory(
                    grade_id=grade.id,
                    old_value=old_val,
                    new_value=new_val,
                    changed_by=changer,
                    reason=reason,
                )
            )

        new_ipk, new_sks = sync_student_gpa(db, grade.student_id)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainValidationError(
            "Gagal memperbarui nilai karena melanggar batasan database."
        ) from exc

    db.refresh(grade)
    result = serialize_grade(grade)
    result["updated_student_ipk"] = new_ipk
    result["updated_student_sks"] = new_sks
    result["audit_recorded"] = True
    return result


def delete_grade(db: Session, grade_id: int) -> Dict[str, Any]:
    """Hapus data nilai dan perbarui otomatis IPK mahasiswa."""
    grade = db.get(Grade, grade_id)
    if not grade:
        raise ResourceNotFoundError(f"Data nilai dengan ID {grade_id} tidak ditemukan.")

    student_id = grade.student_id
    db.delete(grade)
    db.flush()
    new_ipk, new_sks = sync_student_gpa(db, student_id)
    db.commit()
    return {
        "deleted_grade_id": grade_id,
        "updated_student_ipk": new_ipk,
        "updated_student_sks": new_sks,
    }


def list_grades(
    db: Session,
    search: Optional[str] = None,
    nim: Optional[str] = None,
    course_id: Optional[int] = None,
    semester_id: Optional[int] = None,
    letter_grade: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Ambil daftar nilai dengan dukungan pencarian dan filter multi-kriteria."""
    stmt = (
        select(Grade)
        .join(Grade.student)
        .join(Grade.course)
        .join(Grade.semester)
        .options(
            joinedload(Grade.student),
            joinedload(Grade.course),
            joinedload(Grade.semester),
        )
    )

    if nim:
        stmt = stmt.where(Student.nim == nim.strip())
    if course_id:
        stmt = stmt.where(Grade.course_id == course_id)
    if semester_id:
        stmt = stmt.where(Grade.semester_id == semester_id)
    if letter_grade:
        stmt = stmt.where(Grade.letter_grade == letter_grade.strip().upper())
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            Student.nim.ilike(pattern)
            | Student.name.ilike(pattern)
            | Course.code.ilike(pattern)
            | Course.name.ilike(pattern)
            | Semester.name.ilike(pattern)
        )

    stmt = stmt.order_by(
        Semester.semester_order.desc(), Student.nim.asc(), Course.code.asc()
    )
    grades = list(db.execute(stmt).scalars().all())
    return [serialize_grade(g) for g in grades]


def list_audit_trail(
    db: Session,
    nim: Optional[str] = None,
    course_id: Optional[int] = None,
    semester_id: Optional[int] = None,
    changed_by: Optional[str] = None,
    search: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    limit: int = 200,
) -> List[Dict[str, Any]]:
    """Ambil riwayat perubahan nilai langsung dari database view `v_student_grade_history`.

    Mendukung filter mahasiswa (NIM), mata kuliah, semester, pengubah, kata kunci,
    dan rentang tanggal perubahan (`date_from` / `date_to` format YYYY-MM-DD).
    """
    conditions = ["1=1"]
    params: Dict[str, Any] = {"limit": max(1, min(limit, 1000))}

    if nim:
        conditions.append("nim = :nim")
        params["nim"] = nim.strip()
    if course_id:
        conditions.append("course_id = :course_id")
        params["course_id"] = course_id
    if semester_id:
        conditions.append("semester_id = :semester_id")
        params["semester_id"] = semester_id
    if changed_by:
        conditions.append("LOWER(changed_by) LIKE LOWER(:changed_by)")
        params["changed_by"] = f"%{changed_by.strip()}%"
    if date_from:
        try:
            datetime.strptime(date_from.strip(), "%Y-%m-%d")
        except ValueError as exc:
            raise DomainValidationError(
                "Format 'date_from' tidak valid. Gunakan format YYYY-MM-DD."
            ) from exc
        conditions.append("date(changed_at) >= :date_from")
        params["date_from"] = date_from.strip()
    if date_to:
        try:
            datetime.strptime(date_to.strip(), "%Y-%m-%d")
        except ValueError as exc:
            raise DomainValidationError(
                "Format 'date_to' tidak valid. Gunakan format YYYY-MM-DD."
            ) from exc
        conditions.append("date(changed_at) <= :date_to")
        params["date_to"] = date_to.strip()
    if search:
        conditions.append(
            "(LOWER(nim) LIKE LOWER(:q) OR LOWER(student_name) LIKE LOWER(:q) "
            "OR LOWER(course_code) LIKE LOWER(:q) OR LOWER(course_name) LIKE LOWER(:q) "
            "OR LOWER(changed_by) LIKE LOWER(:q) OR LOWER(reason) LIKE LOWER(:q))"
        )
        params["q"] = f"%{search.strip()}%"

    where_clause = " AND ".join(conditions)
    query = text(
        f"""
        SELECT
            id, grade_id, student_id, nim, student_name, program_studi,
            course_id, course_code, course_name, sks,
            semester_id, semester_code, semester_name,
            old_value, new_value, changed_by, changed_at, reason
        FROM v_student_grade_history
        WHERE {where_clause}
        ORDER BY changed_at DESC, id DESC
        LIMIT :limit
        """
    )

    rows = db.execute(query, params).mappings().all()
    return [dict(row) for row in rows]


def get_dashboard_summary(db: Session) -> Dict[str, Any]:
    """Kumpulkan seluruh metrik ringkasan untuk halaman Dashboard utama."""
    total_students = db.execute(select(func.count(Student.id))).scalar() or 0
    total_courses = db.execute(select(func.count(Course.id))).scalar() or 0
    total_semesters = db.execute(select(func.count(Semester.id))).scalar() or 0
    total_grades = db.execute(select(func.count(Grade.id))).scalar() or 0
    total_audit = db.execute(select(func.count(GradeHistory.id))).scalar() or 0

    students = list(db.execute(select(Student).order_by(Student.ipk.desc(), Student.nim.asc())).scalars().all())
    graded_students = [s for s in students if s.total_sks > 0]
    avg_ipk = (
        round(sum(s.ipk for s in graded_students) / len(graded_students), 2)
        if graded_students
        else 0.0
    )

    # Distribusi nilai huruf
    letter_counts = dict(
        db.execute(
            select(Grade.letter_grade, func.count(Grade.id)).group_by(Grade.letter_grade)
        ).all()
    )
    grade_distribution = [
        {
            "letter": letter,
            "count": int(letter_counts.get(letter, 0)),
            "pct": round((letter_counts.get(letter, 0) / total_grades) * 100, 1)
            if total_grades > 0
            else 0.0,
        }
        for letter in VALID_LETTER_GRADES
    ]

    # Distribusi predikat mahasiswa
    pred_counter = Counter(
        get_graduation_predicate(s.ipk, s.total_sks) for s in students
    )
    predicate_order = [
        ("Cum Laude", "emerald"),
        ("Sangat Memuaskan", "blue"),
        ("Memuaskan", "indigo"),
        ("Cukup", "amber"),
        ("Perlu Perbaikan", "rose"),
        ("Belum Ada Nilai", "slate"),
    ]
    predicate_distribution = [
        {"label": label, "badge": badge, "count": int(pred_counter.get(label, 0))}
        for label, badge in predicate_order
    ]

    # Top 5 mahasiswa berdasarkan IPK
    top_students = [
        {
            "nim": s.nim,
            "name": s.name,
            "program_studi": s.program_studi,
            "angkatan": s.angkatan,
            "total_sks": s.total_sks,
            "ipk": round(float(s.ipk), 2),
            "ipk_formatted": f"{s.ipk:.2f}",
            "predikat": get_graduation_predicate(s.ipk, s.total_sks),
            "predicate_badge": get_predicate_badge(s.ipk, s.total_sks),
        }
        for s in graded_students[:5]
    ]

    recent_audit = list_audit_trail(db, limit=6)

    return {
        "kpis": {
            "total_students": int(total_students),
            "total_courses": int(total_courses),
            "total_semesters": int(total_semesters),
            "total_grades": int(total_grades),
            "total_audit_logs": int(total_audit),
            "graded_students_count": len(graded_students),
            "average_ipk": avg_ipk,
            "average_ipk_formatted": f"{avg_ipk:.2f}",
        },
        "grade_distribution": grade_distribution,
        "predicate_distribution": predicate_distribution,
        "top_students": top_students,
        "recent_audit": recent_audit,
    }
