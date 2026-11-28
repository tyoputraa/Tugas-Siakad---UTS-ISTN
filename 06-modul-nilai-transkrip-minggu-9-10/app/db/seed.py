"""Seed data realistis untuk Modul Nilai & Transkrip Akademik.

Mencakup seluruh skenario pengujian aplikasi:
- Mahasiswa semua A (Cum Laude 4.00)
- Mahasiswa nilai campuran (Cum Laude & Sangat Memuaskan)
- Mahasiswa dengan mata kuliah diulang (nilai D -> diulang dapat A)
- Mahasiswa dengan mata kuliah belum lulus (nilai E, tidak masuk hitungan IPK)
- Mahasiswa semester pertama
- Mahasiswa yang belum memiliki nilai (IPK 0.00)
- Riwayat perubahan nilai nyata yang direkam otomatis melalui SQLite database trigger
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.database import SessionLocal, init_db
from app.db.models import Course, Grade, Semester, Student, User
from app.schemas.schemas import GradeCreate, GradeUpdate
from app.services.grade_service import create_grade, update_grade
from app.services.pdf_generator import ensure_dean_signature_png, ensure_university_logo_png


def seed_database(db: Session, force: bool = False) -> dict:
    """Isi data awal realistis secara idempoten."""
    ensure_university_logo_png()
    ensure_dean_signature_png()

    existing_students = db.execute(select(func.count(Student.id))).scalar() or 0
    if existing_students > 0 and not force:
        return {"seeded": False, "message": "Database sudah berisi data."}

    if force:
        # Bersihkan data secara berurutan sesuai foreign key
        db.query(Grade).delete()
        db.query(Student).delete()
        db.query(Course).delete()
        db.query(Semester).delete()
        db.query(User).delete()
        db.commit()

    # 1. Users (Admin & Dosen Pengampu)
    users_data = [
        User(
            username="admin",
            full_name="Dr. Hendra Wijaya, M.Kom.",
            nidn="0401027801",
            email="admin@utn.ac.id",
            role="admin",
            password_hash=hash_password("admin123"),
        ),
        User(
            username="dosen1",
            full_name="Dr. Budi Santoso, M.T.",
            nidn="0412058001",
            email="budi.santoso@utn.ac.id",
            role="dosen",
            password_hash=hash_password("dosen123"),
        ),
        User(
            username="dosen2",
            full_name="Prof. Dr. Siti Rahmawati, M.Sc.",
            nidn="0421087502",
            email="siti.rahmawati@utn.ac.id",
            role="dosen",
            password_hash=hash_password("dosen123"),
        ),
    ]
    db.add_all(users_data)
    db.flush()

    # 2. Semesters (4 periode akademik berurutan)
    semesters_data = [
        Semester(
            code="20241",
            name="Ganjil 2024/2025",
            academic_year="2024/2025",
            term="Ganjil",
            semester_order=1,
            is_active=False,
        ),
        Semester(
            code="20242",
            name="Genap 2024/2025",
            academic_year="2024/2025",
            term="Genap",
            semester_order=2,
            is_active=False,
        ),
        Semester(
            code="20251",
            name="Ganjil 2025/2026",
            academic_year="2025/2026",
            term="Ganjil",
            semester_order=3,
            is_active=False,
        ),
        Semester(
            code="20252",
            name="Genap 2025/2026",
            academic_year="2025/2026",
            term="Genap",
            semester_order=4,
            is_active=True,
        ),
    ]
    db.add_all(semesters_data)
    db.flush()
    sem = {s.code: s for s in semesters_data}

    # 3. Courses (12 mata kuliah dengan bobot SKS 2, 3, 4)
    courses_data = [
        Course(
            code="IF101",
            name="Algoritma dan Pemrograman",
            sks=4,
            recommended_semester=1,
            lecturer_name="Dr. Budi Santoso, M.T.",
        ),
        Course(
            code="IF102",
            name="Matematika Diskrit",
            sks=3,
            recommended_semester=1,
            lecturer_name="Prof. Dr. Siti Rahmawati, M.Sc.",
        ),
        Course(
            code="IF103",
            name="Pengantar Teknologi Informasi",
            sks=2,
            recommended_semester=1,
            lecturer_name="Dr. Hendra Wijaya, M.Kom.",
        ),
        Course(
            code="IF104",
            name="Bahasa Inggris Teknik",
            sks=2,
            recommended_semester=1,
            lecturer_name="Dra. Ratna Dewi, M.Hum.",
        ),
        Course(
            code="IF201",
            name="Struktur Data",
            sks=4,
            recommended_semester=2,
            lecturer_name="Dr. Budi Santoso, M.T.",
        ),
        Course(
            code="IF202",
            name="Sistem Basis Data",
            sks=3,
            recommended_semester=2,
            lecturer_name="Dr. Hendra Wijaya, M.Kom.",
        ),
        Course(
            code="IF203",
            name="Pemrograman Berorientasi Objek",
            sks=3,
            recommended_semester=2,
            lecturer_name="Dr. Budi Santoso, M.T.",
        ),
        Course(
            code="IF204",
            name="Sistem Operasi",
            sks=3,
            recommended_semester=2,
            lecturer_name="Ir. Fajar Pratama, M.Kom.",
        ),
        Course(
            code="IF301",
            name="Rekayasa Perangkat Lunak",
            sks=3,
            recommended_semester=3,
            lecturer_name="Prof. Dr. Siti Rahmawati, M.Sc.",
        ),
        Course(
            code="IF302",
            name="Jaringan Komputer",
            sks=3,
            recommended_semester=3,
            lecturer_name="Ir. Fajar Pratama, M.Kom.",
        ),
        Course(
            code="IF303",
            name="Kecerdasan Buatan",
            sks=3,
            recommended_semester=4,
            lecturer_name="Prof. Dr. Siti Rahmawati, M.Sc.",
        ),
        Course(
            code="IF304",
            name="Etika Profesi Teknologi Informasi",
            sks=2,
            recommended_semester=4,
            lecturer_name="Dr. Hendra Wijaya, M.Kom.",
        ),
    ]
    db.add_all(courses_data)
    db.flush()
    crs = {c.code: c for c in courses_data}

    # 4. Students (8 mahasiswa mencakup seluruh skenario)
    students_data = [
        Student(
            nim="251636001",
            name="Zulkarnaen Putra Prasetyo",
            program_studi="Teknik Informatika",
            angkatan=2024,
            email="zulkarnaen@student.utn.ac.id",
            status="Aktif",
        ),
        Student(
            nim="251636002",
            name="Aulia Rahma Putri",
            program_studi="Teknik Informatika",
            angkatan=2024,
            email="aulia.rahma@student.utn.ac.id",
            status="Aktif",
        ),
        Student(
            nim="251636003",
            name="Dimas Arya Nugroho",
            program_studi="Sistem Informasi",
            angkatan=2024,
            email="dimas.arya@student.utn.ac.id",
            status="Aktif",
        ),
        Student(
            nim="251636004",
            name="Nadia Kusuma Dewi",
            program_studi="Teknik Informatika",
            angkatan=2024,
            email="nadia.kusuma@student.utn.ac.id",
            status="Aktif",
        ),
        Student(
            nim="251636005",
            name="Rizky Fadillah Akbar",
            program_studi="Sistem Informasi",
            angkatan=2024,
            email="rizky.fadillah@student.utn.ac.id",
            status="Aktif",
        ),
        Student(
            nim="251636006",
            name="Siti Nurhaliza",
            program_studi="Teknik Informatika",
            angkatan=2025,
            email="siti.nurhaliza@student.utn.ac.id",
            status="Aktif",
        ),
        Student(
            nim="251636007",
            name="Bagas Pratama",
            program_studi="Rekayasa Perangkat Lunak",
            angkatan=2025,
            email="bagas.pratama@student.utn.ac.id",
            status="Aktif",
        ),
        Student(
            nim="251636008",
            name="Farah Diba Maharani",
            program_studi="Sistem Informasi",
            angkatan=2024,
            email="farah.diba@student.utn.ac.id",
            status="Aktif",
        ),
    ]
    db.add_all(students_data)
    db.commit()

    # 5. Grades (melalui create_grade agar validasi & auto-IPK berjalan nyata)
    # Format: (nim, course_code, semester_code, letter, attendance, actor)
    initial_grades = [
        # 251636001 — Zulkarnaen (Multi-semester, Cum Laude)
        ("251636001", "IF101", "20241", "A", 96.0, "Dr. Budi Santoso, M.T."),
        ("251636001", "IF102", "20241", "A", 92.5, "Prof. Dr. Siti Rahmawati, M.Sc."),
        ("251636001", "IF103", "20241", "B", 88.0, "Dr. Hendra Wijaya, M.Kom."),
        ("251636001", "IF104", "20241", "A", 95.0, "Dr. Hendra Wijaya, M.Kom."),
        ("251636001", "IF201", "20242", "A", 94.0, "Dr. Budi Santoso, M.T."),
        ("251636001", "IF202", "20242", "B", 90.0, "Dr. Hendra Wijaya, M.Kom."),  # akan direvisi ke A!
        ("251636001", "IF203", "20242", "A", 98.0, "Dr. Budi Santoso, M.T."),
        ("251636001", "IF301", "20251", "A", 93.0, "Prof. Dr. Siti Rahmawati, M.Sc."),
        ("251636001", "IF302", "20251", "B", 89.0, "Dr. Budi Santoso, M.T."),
        ("251636001", "IF303", "20252", "A", 97.0, "Prof. Dr. Siti Rahmawati, M.Sc."),
        ("251636001", "IF304", "20252", "A", 100.0, "Dr. Hendra Wijaya, M.Kom."),
        # 251636002 — Aulia Rahma Putri (Semua A -> IPK 4.00)
        ("251636002", "IF101", "20241", "A", 100.0, "Dr. Budi Santoso, M.T."),
        ("251636002", "IF102", "20241", "A", 96.0, "Prof. Dr. Siti Rahmawati, M.Sc."),
        ("251636002", "IF103", "20241", "A", 95.0, "Dr. Hendra Wijaya, M.Kom."),
        ("251636002", "IF201", "20242", "A", 98.0, "Dr. Budi Santoso, M.T."),
        ("251636002", "IF202", "20242", "A", 94.0, "Dr. Hendra Wijaya, M.Kom."),
        ("251636002", "IF301", "20251", "A", 97.0, "Prof. Dr. Siti Rahmawati, M.Sc."),
        # 251636003 — Dimas Arya (Mengulang IF201: D di 20242 -> A di 20252!)
        ("251636003", "IF101", "20241", "B", 85.0, "Dr. Budi Santoso, M.T."),
        ("251636003", "IF102", "20241", "C", 80.0, "Prof. Dr. Siti Rahmawati, M.Sc."),
        ("251636003", "IF103", "20241", "A", 92.0, "Dr. Hendra Wijaya, M.Kom."),
        ("251636003", "IF201", "20242", "D", 78.0, "Dr. Budi Santoso, M.T."),
        ("251636003", "IF202", "20242", "B", 86.0, "Dr. Hendra Wijaya, M.Kom."),
        ("251636003", "IF301", "20251", "C", 82.0, "Prof. Dr. Siti Rahmawati, M.Sc."),  # akan direvisi ke B!
        ("251636003", "IF201", "20252", "A", 95.0, "Dr. Budi Santoso, M.T."),  # MK DIULANG!
        ("251636003", "IF304", "20252", "A", 90.0, "Dr. Hendra Wijaya, M.Kom."),
        # 251636004 — Nadia Kusuma (Campuran, Sangat Memuaskan)
        ("251636004", "IF101", "20241", "B", 88.0, "Dr. Budi Santoso, M.T."),
        ("251636004", "IF102", "20241", "B", 84.0, "Prof. Dr. Siti Rahmawati, M.Sc."),
        ("251636004", "IF103", "20241", "A", 93.0, "Dr. Hendra Wijaya, M.Kom."),
        ("251636004", "IF201", "20242", "C", 81.0, "Dr. Budi Santoso, M.T."),
        ("251636004", "IF202", "20242", "A", 91.0, "Dr. Hendra Wijaya, M.Kom."),
        ("251636004", "IF203", "20242", "B", 87.0, "Dr. Budi Santoso, M.T."),
        ("251636004", "IF302", "20251", "A", 90.0, "Dr. Budi Santoso, M.T."),
        # 251636005 — Rizky Fadillah (Ada nilai E yang belum lulus!)
        ("251636005", "IF101", "20241", "C", 80.0, "Dr. Budi Santoso, M.T."),
        ("251636005", "IF102", "20241", "E", 76.0, "Prof. Dr. Siti Rahmawati, M.Sc."),  # TIDAK LULUS!
        ("251636005", "IF103", "20241", "B", 84.0, "Dr. Hendra Wijaya, M.Kom."),
        ("251636005", "IF202", "20242", "D", 77.5, "Dr. Hendra Wijaya, M.Kom."),  # akan direvisi ke C!
        ("251636005", "IF204", "20242", "B", 85.0, "Dr. Budi Santoso, M.T."),
        # 251636006 — Siti Nurhaliza (Mahasiswa semester pertama saja)
        ("251636006", "IF101", "20251", "A", 95.0, "Dr. Budi Santoso, M.T."),
        ("251636006", "IF102", "20251", "B", 90.0, "Prof. Dr. Siti Rahmawati, M.Sc."),
        ("251636006", "IF103", "20251", "A", 92.0, "Dr. Hendra Wijaya, M.Kom."),
        ("251636006", "IF104", "20251", "B", 88.0, "Dr. Hendra Wijaya, M.Kom."),
        # 251636007 — Bagas Pratama (Sengaja BELUM ADA NILAI -> IPK 0.00)
        # 251636008 — Farah Diba Maharani (Sangat Memuaskan + revisi nilai)
        ("251636008", "IF101", "20241", "B", 89.0, "Dr. Budi Santoso, M.T."),
        ("251636008", "IF102", "20241", "C", 82.0, "Prof. Dr. Siti Rahmawati, M.Sc."),  # direvisi ke B!
        ("251636008", "IF202", "20242", "A", 94.0, "Dr. Hendra Wijaya, M.Kom."),
        ("251636008", "IF203", "20242", "B", 87.0, "Dr. Budi Santoso, M.T."),
        ("251636008", "IF301", "20251", "B", 91.0, "Prof. Dr. Siti Rahmawati, M.Sc."),  # direvisi ke A!
    ]

    created_map: dict[tuple[str, str, str], int] = {}
    for nim, c_code, s_code, letter, att, actor in initial_grades:
        res = create_grade(
            db,
            GradeCreate(
                nim=nim,
                course_id=crs[c_code].id,
                semester_id=sem[s_code].id,
                letter_grade=letter,
                attendance_pct=att,
                input_by=actor,
            ),
            actor_name=actor,
        )
        created_map[(nim, c_code, s_code)] = res["id"]

    # 6. Lakukan 5 revisi nilai nyata sehingga SQLite trigger `trg_grades_after_update`
    # otomatis mencatat riwayat perubahan nilai ke tabel `grade_history`!
    revisions = [
        (
            ("251636001", "IF202", "20242"),
            "A",
            "Koreksi nilai proyek akhir Basis Data setelah verifikasi repositori",
            "Dr. Hendra Wijaya, M.Kom.",
        ),
        (
            ("251636003", "IF301", "20251"),
            "B",
            "Penambahan bobot presentasi tugas kelompok Rekayasa Perangkat Lunak",
            "Prof. Dr. Siti Rahmawati, M.Sc.",
        ),
        (
            ("251636005", "IF202", "20242"),
            "C",
            "Perbaikan nilai setelah ujian susulan praktikum SQL disetujui prodi",
            "Dr. Hendra Wijaya, M.Kom.",
        ),
        (
            ("251636008", "IF102", "20241"),
            "B",
            "Revisi salah input komponen nilai UTS Matematika Diskrit",
            "Prof. Dr. Siti Rahmawati, M.Sc.",
        ),
        (
            ("251636008", "IF301", "20251"),
            "A",
            "Penyesuaian nilai akhir setelah evaluasi dokumentasi SRS",
            "Prof. Dr. Siti Rahmawati, M.Sc.",
        ),
    ]

    for key, new_letter, reason, changer in revisions:
        grade_id = created_map[key]
        update_grade(
            db,
            grade_id,
            GradeUpdate(letter_grade=new_letter, reason=reason, changed_by=changer),
            actor_name=changer,
        )

    return {
        "seeded": True,
        "users": len(users_data),
        "semesters": len(semesters_data),
        "courses": len(courses_data),
        "students": len(students_data),
        "grades": len(initial_grades),
        "audit_revisions": len(revisions),
    }


if __name__ == "__main__":
    init_db()
    with SessionLocal() as session:
        summary = seed_database(session)
        print("Hasil seed database:", summary)
