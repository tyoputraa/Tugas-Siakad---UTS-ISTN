"""Unit test lengkap untuk fungsi perhitungan IPS, IPK, dan Transkrip Akademik.

Mencakup seluruh 10+ skenario wajib Tugas Minggu 9:
1. Mahasiswa dengan seluruh nilai A.
2. Mahasiswa dengan nilai campuran.
3. Mahasiswa dengan mata kuliah yang diulang (nilai tertinggi dipakai).
4. Mahasiswa semester pertama.
5. Mahasiswa yang belum memiliki nilai.
6. Mahasiswa dengan mata kuliah yang belum lulus (nilai E).
7. Mahasiswa dengan jumlah SKS berbeda.
8. Perubahan nilai dari B menjadi A (auto-update IPK + trigger audit trail).
9. Perhitungan IPS pada semester tertentu.
10. Perhitungan IPK kumulatif beberapa semester.
11. Pengulangan dengan nilai lebih rendah tetap memakai nilai tertinggi.
12. Pengambilan data lengkap transkrip & predikat kelulusan via get_transcript(nim).
"""

from __future__ import annotations

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.academic_rules import get_graduation_predicate, letter_to_numeric
from app.db.models import GradeHistory, Student
from app.schemas.schemas import GradeCreate, GradeUpdate
from app.services.gpa_calculator import calculate_ipk, calculate_ips, get_transcript
from app.services.grade_service import (
    DomainValidationError,
    create_grade,
    list_audit_trail,
    update_grade,
)


def _make_student(db: Session, nim: str, name: str = "Mahasiswa Uji") -> Student:
    st = Student(
        nim=nim,
        name=name,
        program_studi="Teknik Informatika",
        angkatan=2024,
        status="Aktif",
    )
    db.add(st)
    db.commit()
    db.refresh(st)
    return st


def _add_grade(db: Session, nim: str, course_id: int, semester_id: int, letter: str, att: float = 90.0) -> dict:
    return create_grade(
        db,
        GradeCreate(
            nim=nim,
            course_id=course_id,
            semester_id=semester_id,
            letter_grade=letter,
            attendance_pct=att,
        ),
        actor_name="Dr. Budi Santoso, M.T.",
    )


def test_01_all_a_grades(db_session: Session, base_catalog: dict):
    """Kasus 1: Mahasiswa dengan seluruh nilai A menghasilkan IPK 4.00 & Cum Laude."""
    st = _make_student(db_session, "250001", "Aulia Sempurna")
    _add_grade(db_session, st.nim, base_catalog["c_alg"].id, base_catalog["sem1"].id, "A")
    _add_grade(db_session, st.nim, base_catalog["c_mat"].id, base_catalog["sem1"].id, "A")
    _add_grade(db_session, st.nim, base_catalog["c_eng"].id, base_catalog["sem1"].id, "A")

    ipk = calculate_ipk(st.nim, db=db_session)
    assert ipk == 4.0
    assert get_graduation_predicate(ipk, total_sks=9) == "Cum Laude"


def test_02_mixed_grades(db_session: Session, base_catalog: dict):
    """Kasus 2: Mahasiswa dengan nilai campuran (A, B, C, D) menghitung bobot secara akurat."""
    st = _make_student(db_session, "250002", "Nadia Campuran")
    # 4*4.0 + 3*3.0 + 2*2.5 + 3*2.0 = 16 + 9 + 5 + 6 = 36 / 12 SKS = 3.00
    _add_grade(db_session, st.nim, base_catalog["c_alg"].id, base_catalog["sem1"].id, "A")  # 4 SKS -> 16
    _add_grade(db_session, st.nim, base_catalog["c_mat"].id, base_catalog["sem1"].id, "B")  # 3 SKS -> 9
    _add_grade(db_session, st.nim, base_catalog["c_eng"].id, base_catalog["sem1"].id, "C")  # 2 SKS -> 5
    _add_grade(db_session, st.nim, base_catalog["c_db"].id, base_catalog["sem2"].id, "D")   # 3 SKS -> 6

    ipk = calculate_ipk(st.nim, db=db_session)
    assert ipk == 3.0
    assert get_graduation_predicate(ipk, total_sks=12) == "Sangat Memuaskan"


def test_03_retaken_course_uses_highest_grade(db_session: Session, base_catalog: dict):
    """Kasus 3: Mata kuliah yang diulang hanya mengambil nilai tertinggi (tidak dobel SKS)."""
    st = _make_student(db_session, "250003", "Dimas Mengulang")
    # Semester 1: IF101 (4 SKS) dapat D (2.0), IF102 (3 SKS) dapat B (3.0)
    _add_grade(db_session, st.nim, base_catalog["c_alg"].id, base_catalog["sem1"].id, "D")
    _add_grade(db_session, st.nim, base_catalog["c_mat"].id, base_catalog["sem1"].id, "B")
    # Semester 2: Mengulang IF101 (4 SKS) dapat A (4.0)
    _add_grade(db_session, st.nim, base_catalog["c_alg"].id, base_catalog["sem2"].id, "A")

    # IPK pakai IF101=A (4*4.0=16) + IF102=B (3*3.0=9) = 25 / 7 = 3.57
    ipk = calculate_ipk(st.nim, db=db_session)
    assert ipk == 3.57
    db_session.refresh(st)
    assert st.total_sks == 7
    assert st.ipk == 3.57


def test_04_first_semester_student(db_session: Session, base_catalog: dict):
    """Kasus 4: Mahasiswa semester pertama memiliki IPS semester 1 sama dengan IPK."""
    st = _make_student(db_session, "250004", "Siti Maba")
    _add_grade(db_session, st.nim, base_catalog["c_alg"].id, base_catalog["sem1"].id, "A")  # 4*4 = 16
    _add_grade(db_session, st.nim, base_catalog["c_mat"].id, base_catalog["sem1"].id, "B")  # 3*3 = 9
    # (16 + 9) / 7 = 3.57
    ips1 = calculate_ips(st.nim, base_catalog["sem1"].code, db=db_session)
    ipk = calculate_ipk(st.nim, db=db_session)
    assert ips1 == 3.57
    assert ipk == ips1


def test_05_student_without_grades_returns_zero(db_session: Session, base_catalog: dict):
    """Kasus 5: Mahasiswa yang belum memiliki nilai mengembalikan IPS 0.0 dan IPK 0.0."""
    st = _make_student(db_session, "250005", "Bagas Baru")
    assert calculate_ipk(st.nim, db=db_session) == 0.0
    assert calculate_ips(st.nim, base_catalog["sem1"].id, db=db_session) == 0.0

    transcript = get_transcript(st.nim, db=db_session)
    assert transcript["summary"]["ipk"] == 0.0
    assert transcript["summary"]["total_sks"] == 0
    assert transcript["summary"]["predikat"] == "Belum Ada Nilai"
    assert transcript["is_complete"] is False
    assert len(transcript["warnings"]) >= 1


def test_06_failed_courses_excluded_from_gpa(db_session: Session, base_catalog: dict):
    """Kasus 6: Mata kuliah belum lulus (nilai E = 0.0) tidak dihitung dalam IPS maupun IPK."""
    st = _make_student(db_session, "250006", "Rizky Ada E")
    _add_grade(db_session, st.nim, base_catalog["c_alg"].id, base_catalog["sem1"].id, "A")  # 4 SKS, lulus
    _add_grade(db_session, st.nim, base_catalog["c_mat"].id, base_catalog["sem1"].id, "E")  # 3 SKS, TIDAK lulus

    # Hanya IF101 (4 SKS, A=4.0) yang dihitung -> IPS = 4.0, IPK = 4.0, SKS lulus = 4
    assert calculate_ips(st.nim, "20241", db=db_session) == 4.0
    assert calculate_ipk(st.nim, db=db_session) == 4.0
    db_session.refresh(st)
    assert st.total_sks == 4

    # Mahasiswa yang hanya punya nilai E -> IPK harus 0.0
    st_only_e = _make_student(db_session, "250006B", "Semua E")
    _add_grade(db_session, st_only_e.nim, base_catalog["c_mat"].id, base_catalog["sem1"].id, "E")
    assert calculate_ipk(st_only_e.nim, db=db_session) == 0.0


def test_07_different_sks_weights(db_session: Session, base_catalog: dict):
    """Kasus 7: Perhitungan berbobot SKS berbeda (4 SKS A + 2 SKS D = 3.33, bukan 3.00)."""
    st = _make_student(db_session, "250007", "Bobot SKS")
    _add_grade(db_session, st.nim, base_catalog["c_alg"].id, base_catalog["sem1"].id, "A")  # 4 * 4.0 = 16
    _add_grade(db_session, st.nim, base_catalog["c_eng"].id, base_catalog["sem1"].id, "D")  # 2 * 2.0 = 4
    # (16 + 4) / 6 = 20 / 6 = 3.33
    assert calculate_ipk(st.nim, db=db_session) == 3.33


def test_08_grade_change_b_to_a_updates_ipk_and_records_audit(db_session: Session, base_catalog: dict):
    """Kasus 8: Perubahan nilai B menjadi A memperbarui IPK otomatis & memicu SQLite trigger audit trail."""
    st = _make_student(db_session, "250008", "Revisi Nilai")
    created = _add_grade(db_session, st.nim, base_catalog["c_mat"].id, base_catalog["sem1"].id, "B")
    assert calculate_ipk(st.nim, db=db_session) == 3.0

    updated = update_grade(
        db_session,
        created["id"],
        GradeUpdate(
            letter_grade="A",
            reason="Koreksi nilai UAS setelah pengecekan ulang lembar jawaban",
            changed_by="Prof. Dr. Siti Rahmawati, M.Sc.",
        ),
        actor_name="Prof. Dr. Siti Rahmawati, M.Sc.",
    )

    assert updated["letter_grade"] == "A"
    assert updated["numeric_grade"] == letter_to_numeric("A")
    assert updated["updated_student_ipk"] == 4.0
    assert calculate_ipk(st.nim, db=db_session) == 4.0

    # Verifikasi database trigger otomatis mencatat grade_history
    history_rows = list(db_session.execute(select(GradeHistory)).scalars().all())
    assert len(history_rows) == 1
    assert history_rows[0].old_value == "B (3.00)"
    assert history_rows[0].new_value == "A (4.00)"
    assert history_rows[0].changed_by == "Prof. Dr. Siti Rahmawati, M.Sc."
    assert "Koreksi nilai UAS" in history_rows[0].reason

    # Verifikasi view `v_student_grade_history` mengembalikan log berdasarkan NIM
    view_rows = list_audit_trail(db_session, nim=st.nim)
    assert len(view_rows) == 1
    assert view_rows[0]["nim"] == st.nim
    assert view_rows[0]["course_code"] == "IF102"


def test_09_ips_specific_semester(db_session: Session, base_catalog: dict):
    """Kasus 9: Perhitungan IPS hanya menghitung mata kuliah pada semester yang dipilih."""
    st = _make_student(db_session, "250009", "IPS Spesifik")
    # Semester 1: 4*4.0 + 2*3.0 = 22 / 6 = 3.67
    _add_grade(db_session, st.nim, base_catalog["c_alg"].id, base_catalog["sem1"].id, "A")
    _add_grade(db_session, st.nim, base_catalog["c_eng"].id, base_catalog["sem1"].id, "B")
    # Semester 2: 3*2.0 + 4*3.0 = 18 / 7 = 2.57
    _add_grade(db_session, st.nim, base_catalog["c_db"].id, base_catalog["sem2"].id, "D")
    _add_grade(db_session, st.nim, base_catalog["c_os"].id, base_catalog["sem2"].id, "B")

    assert calculate_ips(st.nim, "20241", db=db_session) == 3.67
    assert calculate_ips(st.nim, "20242", db=db_session) == 2.57
    # Semester 3 belum ada nilai -> 0.0
    assert calculate_ips(st.nim, "20251", db=db_session) == 0.0


def test_10_cumulative_ipk_multiple_semesters(db_session: Session, base_catalog: dict):
    """Kasus 10: Perhitungan IPK kumulatif gabungan lintas 3 semester."""
    st = _make_student(db_session, "250010", "Multi Semester")
    # Sem 1: IF101 (4 SKS, A=4.0 -> 16), IF102 (3 SKS, B=3.0 -> 9)
    _add_grade(db_session, st.nim, base_catalog["c_alg"].id, base_catalog["sem1"].id, "A")
    _add_grade(db_session, st.nim, base_catalog["c_mat"].id, base_catalog["sem1"].id, "B")
    # Sem 2: IF201 (3 SKS, A=4.0 -> 12), IF202 (4 SKS, C=2.5 -> 10)
    _add_grade(db_session, st.nim, base_catalog["c_db"].id, base_catalog["sem2"].id, "A")
    _add_grade(db_session, st.nim, base_catalog["c_os"].id, base_catalog["sem2"].id, "C")
    # Sem 3: IF301 (3 SKS, A=4.0 -> 12)
    _add_grade(db_session, st.nim, base_catalog["c_ai"].id, base_catalog["sem3"].id, "A")

    # Total Mutu = 16 + 9 + 12 + 10 + 12 = 59; Total SKS = 4 + 3 + 3 + 4 + 3 = 17
    # IPK = 59 / 17 = 3.4705... -> 3.47
    ipk = calculate_ipk(st.nim, db=db_session)
    assert ipk == 3.47
    transcript = get_transcript(st.nim, db=db_session)
    assert len(transcript["semesters"]) == 3
    assert transcript["summary"]["total_sks"] == 17
    assert transcript["summary"]["ipk_formatted"] == "3.47"
    assert transcript["summary"]["predikat"] == "Sangat Memuaskan"


def test_11_retake_lower_grade_keeps_higher_score(db_session: Session, base_catalog: dict):
    """Kasus tambahan 11: Jika mengulang MK dan mendapat nilai lebih rendah, IPK tetap memakai nilai tertinggi."""
    st = _make_student(db_session, "250011", "Retake Menurun")
    _add_grade(db_session, st.nim, base_catalog["c_alg"].id, base_catalog["sem1"].id, "A")
    _add_grade(db_session, st.nim, base_catalog["c_alg"].id, base_catalog["sem2"].id, "C")
    assert calculate_ipk(st.nim, db=db_session) == 4.0


def test_12_attendance_below_75_rejected_in_backend(db_session: Session, base_catalog: dict):
    """Kasus tambahan 12: Validasi presensi < 75% ditolak di backend."""
    st = _make_student(db_session, "250012", "Presensi Kurang")
    with pytest.raises(ValueError, match="75%"):
        GradeCreate(
            nim=st.nim,
            course_id=base_catalog["c_alg"].id,
            semester_id=base_catalog["sem1"].id,
            letter_grade="A",
            attendance_pct=74.5,
        )
    # Validasi langsung juga menolak saat melewati schema dengan construct
    bypass = GradeCreate.model_construct(
        nim=st.nim,
        course_id=base_catalog["c_alg"].id,
        semester_id=base_catalog["sem1"].id,
        letter_grade="A",
        attendance_pct=60.0,
        input_by="Dosen",
    )
    with pytest.raises(DomainValidationError, match="75%"):
        create_grade(db_session, bypass, actor_name="Dosen")


def test_13_audit_trail_trigger_prevents_tampering_and_logs_attendance_update(
    db_session: Session, base_catalog: dict
):
    """Kasus tambahan 13: Audit trail mencatat perubahan presensi dan memblokir UPDATE pada grade_history."""
    st = _make_student(db_session, "250013", "Audit Immutability")
    created = _add_grade(db_session, st.nim, base_catalog["c_alg"].id, base_catalog["sem1"].id, "B", att=80.0)

    # Update presensi saja tetap menghasilkan catatan audit
    update_grade(
        db_session,
        created["id"],
        GradeUpdate(
            letter_grade="B",
            attendance_pct=92.0,
            reason="Rekap ulang presensi perkuliahan dari berita acara kelas",
            changed_by="Dr. Budi Santoso, M.T.",
        ),
        actor_name="Dr. Budi Santoso, M.T.",
    )
    history = list(db_session.execute(select(GradeHistory)).scalars().all())
    assert len(history) == 1
    assert "80.0%" in (history[0].old_value or "")
    assert "92.0%" in history[0].new_value

    # Coba ubah paksa tabel grade_history -> HARUS ditolak trigger trg_grade_history_prevent_update!
    with pytest.raises(IntegrityError, match="tidak dapat diubah"):
        db_session.execute(
            text("UPDATE grade_history SET reason = 'dipalsukan' WHERE id = :hid"),
            {"hid": history[0].id},
        )
        db_session.commit()
    db_session.rollback()
