"""Business logic terpisah untuk perhitungan IPS, IPK, dan penyusunan Transkrip Akademik.

Fungsi utama yang disediakan sesuai spesifikasi Tugas Minggu 9:
- calculate_ips(nim, semester, db=None)
- calculate_ipk(nim, db=None)
- get_transcript(nim, db=None)

Aturan perhitungan:
- Rumus: IP = Σ(SKS × Nilai Angka) / Σ(SKS)
- Hanya menghitung mata kuliah yang sudah lulus (minimal nilai D / angka >= 2.0).
- Jika mata kuliah diulang pada semester berbeda, IPK menggunakan nilai tertinggi.
- Jika mahasiswa belum memiliki nilai lulus, kembalikan 0.0.
"""

from __future__ import annotations

from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime
from typing import Dict, Generator, List, Optional, Tuple, Union

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.academic_rules import (
    get_graduation_predicate,
    get_predicate_badge,
    is_passing_numeric,
)
from app.core.config import settings
from app.db.database import SessionLocal
from app.db.models import Grade, Semester, Student


BULAN_ID = [
    "",
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
]


def format_tanggal_indonesia(dt: datetime | None = None) -> str:
    """Format tanggal ke gaya resmi bahasa Indonesia, misal: '25 November 2026'."""
    now = dt or datetime.now()
    return f"{now.day} {BULAN_ID[now.month]} {now.year}"


@contextmanager
def _session_scope(db: Optional[Session]) -> Generator[Session, None, None]:
    """Gunakan session yang diteruskan, atau buka session baru jika dipanggil langsung."""
    if db is not None:
        yield db
        return
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def _get_student_by_nim(db: Session, nim: str) -> Student:
    cleaned = (nim or "").strip()
    student = db.execute(select(Student).where(Student.nim == cleaned)).scalar_one_or_none()
    if not student:
        raise ValueError(f"Mahasiswa dengan NIM '{nim}' tidak ditemukan.")
    return student


def _resolve_semester(db: Session, semester: Union[int, str, Semester]) -> Semester:
    """Cari semester berdasarkan objek Semester, ID, kode, nama, atau urutan semester."""
    if isinstance(semester, Semester):
        return semester

    if isinstance(semester, int):
        found = db.get(Semester, semester)
        if found:
            return found
        found_by_order = db.execute(
            select(Semester).where(Semester.semester_order == semester)
        ).scalar_one_or_none()
        if found_by_order:
            return found_by_order
        raise ValueError(f"Semester dengan identifier '{semester}' tidak ditemukan.")

    key = str(semester).strip()
    if key.isdigit():
        num = int(key)
        found = db.execute(
            select(Semester).where(
                (Semester.code == key) | (Semester.id == num) | (Semester.semester_order == num)
            )
        ).scalar_one_or_none()
        if found:
            return found

    found_text = db.execute(
        select(Semester).where((Semester.code == key) | (Semester.name == key))
    ).scalar_one_or_none()
    if found_text:
        return found_text

    raise ValueError(f"Semester '{semester}' tidak ditemukan.")


def _fetch_student_grades(db: Session, student_id: int) -> List[Grade]:
    """Ambil seluruh nilai mahasiswa lengkap dengan relasi mata kuliah dan semester."""
    stmt = (
        select(Grade)
        .options(joinedload(Grade.course), joinedload(Grade.semester))
        .where(Grade.student_id == student_id)
    )
    grades = list(db.execute(stmt).scalars().all())
    grades.sort(key=lambda g: (g.semester.semester_order, g.semester.code, g.course.code, g.id))
    return grades


def _select_best_grades_per_course(grades: List[Grade]) -> Dict[int, Grade]:
    """Untuk setiap mata kuliah (course_id), pilih percobaan dengan nilai angka tertinggi.

    Jika nilai sama, pilih percobaan terbaru berdasarkan urutan semester & ID.
    """
    best_by_course: Dict[int, Grade] = {}
    for grade in grades:
        cid = grade.course_id
        current = best_by_course.get(cid)
        if current is None:
            best_by_course[cid] = grade
            continue
        if grade.numeric_grade > current.numeric_grade:
            best_by_course[cid] = grade
        elif grade.numeric_grade == current.numeric_grade:
            if (grade.semester.semester_order, grade.id) > (
                current.semester.semester_order,
                current.id,
            ):
                best_by_course[cid] = grade
    return best_by_course


def _compute_gpa_from_grades(grades: List[Grade]) -> Tuple[float, int, float]:
    """Hitung (GPA, total_sks_lulus, total_mutu) hanya dari mata kuliah yang lulus (>= 2.0)."""
    total_sks = 0
    total_mutu = 0.0
    for grade in grades:
        if not is_passing_numeric(grade.numeric_grade):
            continue
        sks = int(grade.course.sks)
        total_sks += sks
        total_mutu += sks * float(grade.numeric_grade)

    if total_sks == 0:
        return 0.0, 0, 0.0

    gpa = round(total_mutu / total_sks, 2)
    return gpa, total_sks, round(total_mutu, 2)


# =====================================================================
# FUNGSI WAJIB BUSINESS LOGIC (SESUAI SPESIFIKASI TUGAS MINGGU 9)
# =====================================================================


def calculate_ips(
    nim: str,
    semester: Union[int, str, Semester],
    db: Optional[Session] = None,
) -> float:
    """Menghitung Indeks Prestasi Semester (IPS) mahasiswa pada semester tertentu.

    Ketentuan:
    - Hanya menghitung mata kuliah yang lulus (nilai minimal D / angka >= 2.0).
    - Jika belum ada nilai lulus pada semester tersebut, mengembalikan 0.0.
    """
    with _session_scope(db) as session:
        student = _get_student_by_nim(session, nim)
        sem = _resolve_semester(session, semester)
        stmt = (
            select(Grade)
            .options(joinedload(Grade.course))
            .where(Grade.student_id == student.id, Grade.semester_id == sem.id)
        )
        grades = list(session.execute(stmt).scalars().all())
        ips, _, _ = _compute_gpa_from_grades(grades)
        return ips


def calculate_ipk(nim: str, db: Optional[Session] = None) -> float:
    """Menghitung Indeks Prestasi Kumulatif (IPK) mahasiswa dari seluruh semester.

    Ketentuan:
    - Hanya menghitung mata kuliah yang lulus (minimal D / angka >= 2.0).
    - Jika mata kuliah diulang, hanya nilai tertinggi yang dihitung.
    - Jika mahasiswa belum memiliki nilai lulus, mengembalikan 0.0.
    """
    with _session_scope(db) as session:
        student = _get_student_by_nim(session, nim)
        grades = _fetch_student_grades(session, student.id)
        if not grades:
            return 0.0
        best_grades = list(_select_best_grades_per_course(grades).values())
        ipk, _, _ = _compute_gpa_from_grades(best_grades)
        return ipk


def calculate_ips_detail(
    nim: str,
    semester: Union[int, str, Semester],
    db: Optional[Session] = None,
) -> dict:
    """Kembalikan rincian lengkap perhitungan IPS pada semester tertentu."""
    with _session_scope(db) as session:
        student = _get_student_by_nim(session, nim)
        sem = _resolve_semester(session, semester)
        stmt = (
            select(Grade)
            .options(joinedload(Grade.course))
            .where(Grade.student_id == student.id, Grade.semester_id == sem.id)
        )
        grades = list(session.execute(stmt).scalars().all())
        grades.sort(key=lambda g: g.course.code)

        ips, sks_passed, total_mutu = _compute_gpa_from_grades(grades)
        sks_taken = sum(int(g.course.sks) for g in grades)

        courses = []
        for g in grades:
            passed = is_passing_numeric(g.numeric_grade)
            mutu = round(g.course.sks * g.numeric_grade, 2)
            courses.append(
                {
                    "grade_id": g.id,
                    "course_id": g.course_id,
                    "course_code": g.course.code,
                    "course_name": g.course.name,
                    "sks": g.course.sks,
                    "letter_grade": g.letter_grade,
                    "numeric_grade": round(float(g.numeric_grade), 2),
                    "mutu": mutu,
                    "attendance_pct": round(float(g.attendance_pct), 2),
                    "is_passed": passed,
                    "included_in_ips": passed,
                }
            )

        return {
            "nim": student.nim,
            "student_name": student.name,
            "semester_id": sem.id,
            "semester_code": sem.code,
            "semester_name": sem.name,
            "ips": ips,
            "ips_formatted": f"{ips:.2f}",
            "sks_taken": sks_taken,
            "sks_passed": sks_passed,
            "total_mutu": total_mutu,
            "courses": courses,
        }


def calculate_ipk_detail(nim: str, db: Optional[Session] = None) -> dict:
    """Kembalikan rincian perhitungan IPK kumulatif beserta riwayat pengulangan MK dan tren IPS."""
    with _session_scope(db) as session:
        student = _get_student_by_nim(session, nim)
        grades = _fetch_student_grades(session, student.id)

        attempts_by_course: Dict[int, List[Grade]] = defaultdict(list)
        grades_by_semester: Dict[int, List[Grade]] = defaultdict(list)
        semester_map: Dict[int, Semester] = {}

        for g in grades:
            attempts_by_course[g.course_id].append(g)
            grades_by_semester[g.semester_id].append(g)
            semester_map[g.semester_id] = g.semester

        best_by_course = _select_best_grades_per_course(grades)
        best_grades = list(best_by_course.values())
        best_grades.sort(key=lambda g: (g.semester.semester_order, g.course.code))

        ipk, total_sks_passed, total_mutu = _compute_gpa_from_grades(best_grades)
        total_sks_taken = sum(int(g.course.sks) for g in grades)
        predikat = get_graduation_predicate(ipk, total_sks_passed)
        predicate_badge = get_predicate_badge(ipk, total_sks_passed)

        cumulative_courses = []
        for cid, best in sorted(
            best_by_course.items(), key=lambda kv: (kv[1].semester.semester_order, kv[1].course.code)
        ):
            all_attempts = attempts_by_course[cid]
            passed = is_passing_numeric(best.numeric_grade)
            cumulative_courses.append(
                {
                    "course_id": cid,
                    "course_code": best.course.code,
                    "course_name": best.course.name,
                    "sks": best.course.sks,
                    "best_letter_grade": best.letter_grade,
                    "best_numeric_grade": round(float(best.numeric_grade), 2),
                    "best_semester": best.semester.name,
                    "mutu": round(best.course.sks * best.numeric_grade, 2),
                    "is_passed": passed,
                    "is_retake": len(all_attempts) > 1,
                    "attempt_count": len(all_attempts),
                    "attempts": [
                        {
                            "semester_name": att.semester.name,
                            "letter_grade": att.letter_grade,
                            "numeric_grade": round(float(att.numeric_grade), 2),
                            "is_selected": att.id == best.id,
                        }
                        for att in all_attempts
                    ],
                }
            )

        semester_trend = []
        for sem_id, sem_obj in sorted(
            semester_map.items(), key=lambda kv: (kv[1].semester_order, kv[1].code)
        ):
            sem_grades = grades_by_semester[sem_id]
            sem_ips, sem_sks_passed, sem_mutu = _compute_gpa_from_grades(sem_grades)
            semester_trend.append(
                {
                    "semester_id": sem_obj.id,
                    "semester_code": sem_obj.code,
                    "semester_name": sem_obj.name,
                    "ips": sem_ips,
                    "ips_formatted": f"{sem_ips:.2f}",
                    "sks_taken": sum(int(g.course.sks) for g in sem_grades),
                    "sks_passed": sem_sks_passed,
                    "mutu": sem_mutu,
                    "course_count": len(sem_grades),
                }
            )

        return {
            "nim": student.nim,
            "student_name": student.name,
            "program_studi": student.program_studi,
            "angkatan": student.angkatan,
            "ipk": ipk,
            "ipk_formatted": f"{ipk:.2f}",
            "total_sks_passed": total_sks_passed,
            "total_sks_taken": total_sks_taken,
            "total_mutu": total_mutu,
            "predikat": predikat,
            "predicate_badge": predicate_badge,
            "unique_course_count": len(best_by_course),
            "retake_course_count": sum(1 for c in cumulative_courses if c["is_retake"]),
            "failed_course_count": sum(1 for c in cumulative_courses if not c["is_passed"]),
            "courses": cumulative_courses,
            "semester_trend": semester_trend,
        }


def get_transcript(nim: str, db: Optional[Session] = None) -> dict:
    """Mengambil seluruh data akademik mahasiswa secara lengkap untuk transkrip & PDF."""
    with _session_scope(db) as session:
        student = _get_student_by_nim(session, nim)
        grades = _fetch_student_grades(session, student.id)

        attempts_by_course: Dict[int, List[Grade]] = defaultdict(list)
        grades_by_semester: Dict[int, List[Grade]] = defaultdict(list)
        semester_map: Dict[int, Semester] = {}

        for g in grades:
            attempts_by_course[g.course_id].append(g)
            grades_by_semester[g.semester_id].append(g)
            semester_map[g.semester_id] = g.semester

        best_by_course = _select_best_grades_per_course(grades)
        best_ids = {g.id for g in best_by_course.values()}
        ipk, total_sks_passed, total_mutu = _compute_gpa_from_grades(
            list(best_by_course.values())
        )
        total_sks_taken = sum(int(g.course.sks) for g in grades)
        predikat = get_graduation_predicate(ipk, total_sks_passed)
        predicate_badge = get_predicate_badge(ipk, total_sks_passed)

        # Validasi kelengkapan biodata & nilai mahasiswa
        warnings: List[str] = []
        if not (student.nim and student.nim.strip()):
            warnings.append("NIM mahasiswa belum dilengkapi.")
        if not (student.name and student.name.strip()):
            warnings.append("Nama mahasiswa belum dilengkapi.")
        if not (student.program_studi and student.program_studi.strip()):
            warnings.append("Program studi mahasiswa belum dilengkapi.")
        if not student.angkatan:
            warnings.append("Tahun angkatan mahasiswa belum dilengkapi.")
        if not grades:
            warnings.append(
                "Mahasiswa ini belum memiliki data nilai mata kuliah di database."
            )
        elif total_sks_passed == 0:
            warnings.append(
                "Mahasiswa belum memiliki mata kuliah yang lulus (nilai minimal D / 2.00)."
            )

        semesters_data = []
        has_retake = False
        has_failed = False

        for sem_id, sem_obj in sorted(
            semester_map.items(), key=lambda kv: (kv[1].semester_order, kv[1].code)
        ):
            sem_grades = sorted(grades_by_semester[sem_id], key=lambda g: g.course.code)
            sem_ips, sem_sks_passed, sem_mutu = _compute_gpa_from_grades(sem_grades)
            sem_sks_taken = sum(int(g.course.sks) for g in sem_grades)

            course_rows = []
            for idx, g in enumerate(sem_grades, start=1):
                passed = is_passing_numeric(g.numeric_grade)
                is_retake = len(attempts_by_course[g.course_id]) > 1
                is_best = g.id in best_ids
                if is_retake:
                    has_retake = True
                if not passed:
                    has_failed = True

                course_rows.append(
                    {
                        "no": idx,
                        "grade_id": g.id,
                        "kode_mk": g.course.code,
                        "nama_mk": g.course.name,
                        "sks": int(g.course.sks),
                        "nilai_huruf": g.letter_grade,
                        "nilai_angka": round(float(g.numeric_grade), 2),
                        "mutu": round(int(g.course.sks) * float(g.numeric_grade), 2),
                        "attendance_pct": round(float(g.attendance_pct), 2),
                        "is_passed": passed,
                        "is_retake": is_retake,
                        "is_best_attempt": is_best,
                        "included_in_ipk": passed and is_best,
                    }
                )

            semesters_data.append(
                {
                    "semester_id": sem_obj.id,
                    "semester_code": sem_obj.code,
                    "semester_name": sem_obj.name,
                    "academic_year": sem_obj.academic_year,
                    "term": sem_obj.term,
                    "semester_order": sem_obj.semester_order,
                    "courses": course_rows,
                    "sks_taken": sem_sks_taken,
                    "sks_passed": sem_sks_passed,
                    "mutu_total": sem_mutu,
                    "ips": sem_ips,
                    "ips_formatted": f"{sem_ips:.2f}",
                }
            )

        now = datetime.now()
        doc_number = f"TRK/{student.angkatan}/{student.nim}/{now.strftime('%Y%m')}"

        return {
            "document_number": doc_number,
            "is_complete": len(warnings) == 0,
            "warnings": warnings,
            "has_retake": has_retake,
            "has_failed": has_failed,
            "student": {
                "id": student.id,
                "nim": student.nim,
                "name": student.name,
                "program_studi": student.program_studi,
                "angkatan": student.angkatan,
                "email": student.email or "-",
                "status": student.status,
            },
            "semesters": semesters_data,
            "summary": {
                "total_sks": total_sks_passed,
                "total_sks_taken": total_sks_taken,
                "total_mutu": total_mutu,
                "total_courses_passed": sum(
                    1 for g in best_by_course.values() if is_passing_numeric(g.numeric_grade)
                ),
                "total_courses_failed": sum(
                    1
                    for g in best_by_course.values()
                    if not is_passing_numeric(g.numeric_grade)
                ),
                "ipk": ipk,
                "ipk_formatted": f"{ipk:.2f}",
                "predikat": predikat,
                "predicate_badge": predicate_badge,
            },
            "institution": {
                "university_name": settings.UNIVERSITY_NAME,
                "faculty_name": settings.FACULTY_NAME,
                "university_address": settings.UNIVERSITY_ADDRESS,
                "issued_place": settings.UNIVERSITY_CITY,
                "issued_date": format_tanggal_indonesia(now),
                "dean_name": settings.DEAN_NAME,
                "dean_nip": settings.DEAN_NIP,
                "dean_title": settings.DEAN_TITLE,
            },
        }


def sync_student_gpa(db: Session, student_id: int) -> Tuple[float, int]:
    """Hitung ulang IPK & total SKS lulus mahasiswa lalu simpan otomatis ke tabel students."""
    student = db.get(Student, student_id)
    if not student:
        raise ValueError(f"Mahasiswa dengan ID {student_id} tidak ditemukan.")

    grades = _fetch_student_grades(db, student.id)
    best_grades = list(_select_best_grades_per_course(grades).values())
    ipk, total_sks_passed, _ = _compute_gpa_from_grades(best_grades)

    student.ipk = ipk
    student.total_sks = total_sks_passed
    db.flush()
    return ipk, total_sks_passed


def sync_students_for_course(db: Session, course_id: int) -> int:
    """Hitung ulang IPK seluruh mahasiswa yang mengambil mata kuliah tertentu (mis. saat SKS diubah)."""
    student_ids = list(
        db.execute(select(Grade.student_id).where(Grade.course_id == course_id).distinct())
        .scalars()
        .all()
    )
    for sid in student_ids:
        sync_student_gpa(db, sid)
    return len(student_ids)


def sync_all_students_gpa(db: Session) -> int:
    """Pastikan seluruh IPK & total SKS pada tabel students sinkron dengan business logic."""
    student_ids = list(db.execute(select(Student.id)).scalars().all())
    for sid in student_ids:
        sync_student_gpa(db, sid)
    db.commit()
    return len(student_ids)
