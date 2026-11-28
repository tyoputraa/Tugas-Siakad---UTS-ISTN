"""Seeder data demo realistis untuk menguji presensi QR, laporan, dan AI Insights."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.entities import (
    Attendance,
    AttendanceSession,
    AttendanceStatus,
    Course,
    Enrollment,
    Lecturer,
    ScanAuditLog,
    Schedule,
    Student,
)


def _past_date_for_weekday(reference_date, target_weekday: int, weeks_ago: int):
    """Menghitung tanggal lampau yang jatuh tepat pada hari target_weekday."""
    days_back = (reference_date.weekday() - target_weekday) % 7
    if days_back == 0:
        days_back = 7
    return reference_date - timedelta(days=days_back + (weeks_ago - 1) * 7)


def seed_demo_data(db: Session, *, force: bool = False) -> dict[str, int]:
    """
    Mengisi database dengan data demo mahasiswa, dosen, mata kuliah, jadwal,
    enrollment, sesi presensi historis, serta data hadir/terlambat/tidak_hadir.
    """
    existing_students = db.scalar(select(Student.id).limit(1))
    if existing_students is not None and not force:
        return {"seeded": 0}

    settings = get_settings()
    tz = settings.timezone
    now_local = datetime.now(tz)
    today_weekday = now_local.weekday()
    today_date = now_local.date()

    # 1. Dosen (4 dosen)
    lecturers_data = [
        ("0012058501", "Dr. Andi Wijaya, M.Kom.", "andi.wijaya@kampus.ac.id", "Teknik Informatika"),
        ("0018098202", "Prof. Siti Rahmawati, Ph.D.", "siti.rahmawati@kampus.ac.id", "Sistem Informasi"),
        ("0024038903", "Budi Hartono, S.T., M.T.", "budi.hartono@kampus.ac.id", "Rekayasa Perangkat Lunak"),
        ("0009119104", "Dr. Dewi Lestari, M.Sc.", "dewi.lestari@kampus.ac.id", "Kecerdasan Buatan"),
    ]
    lecturers: dict[str, Lecturer] = {}
    for nidn, name, email, dept in lecturers_data:
        lec = Lecturer(nidn=nidn, name=name, email=email, department=dept)
        db.add(lec)
        lecturers[nidn] = lec
    db.flush()

    # 2. Mahasiswa (12 mahasiswa)
    students_data = [
        ("2024001", "Ahmad Fauzan", "2024001@student.kampus.ac.id", "Teknik Informatika", 2024),
        ("2024002", "Budi Santoso", "2024002@student.kampus.ac.id", "Teknik Informatika", 2024),
        ("2024003", "Citra Dewi", "2024003@student.kampus.ac.id", "Teknik Informatika", 2024),
        ("2024004", "Dimas Pratama", "2024004@student.kampus.ac.id", "Teknik Informatika", 2024),
        ("2024005", "Eka Putri", "2024005@student.kampus.ac.id", "Sistem Informasi", 2024),
        ("2024006", "Fajar Nugroho", "2024006@student.kampus.ac.id", "Teknik Informatika", 2024),
        ("2024007", "Galih Permana", "2024007@student.kampus.ac.id", "Teknik Informatika", 2024),
        ("2024008", "Hana Salsabila", "2024008@student.kampus.ac.id", "Sistem Informasi", 2024),
        ("2024009", "Irfan Hakim", "2024009@student.kampus.ac.id", "Teknik Informatika", 2024),
        ("2024010", "Jihan Aulia", "2024010@student.kampus.ac.id", "Sistem Informasi", 2024),
        ("2024011", "Kevin Mahendra", "2024011@student.kampus.ac.id", "Teknik Informatika", 2024),
        ("2024012", "Laila Nuraini", "2024012@student.kampus.ac.id", "Sistem Informasi", 2024),
    ]
    students: dict[str, Student] = {}
    for nim, name, email, prodi, angkatan in students_data:
        stu = Student(nim=nim, name=name, email=email, program_studi=prodi, angkatan=angkatan)
        db.add(stu)
        students[nim] = stu
    db.flush()

    # 3. Mata Kuliah (5 mata kuliah)
    courses_data = [
        ("IF301", "Pemrograman Berorientasi Objek", 3, "Ganjil 2026/2027", "0012058501"),
        ("IF302", "Basis Data Lanjut", 3, "Ganjil 2026/2027", "0018098202"),
        ("IF303", "Rekayasa Perangkat Lunak", 3, "Ganjil 2026/2027", "0024038903"),
        ("IF304", "Kecerdasan Buatan", 3, "Ganjil 2026/2027", "0009119104"),
        ("IF305", "Keamanan Jaringan", 3, "Ganjil 2026/2027", "0012058501"),
    ]
    courses: dict[str, Course] = {}
    for code, name, sks, semester, lec_nidn in courses_data:
        course = Course(
            code=code,
            name=name,
            sks=sks,
            semester=semester,
            lecturer_id=lecturers[lec_nidn].id,
        )
        db.add(course)
        courses[code] = course
    db.flush()

    # 4. Jadwal Kuliah
    # IF301 & IF302 selalu dijadwalkan pada HARI INI agar langsung dapat diuji live QR & scan.
    # IF303 selalu pada hari Senin jam 07:00 untuk mendemonstrasikan pola absensi Senin pagi.
    # IF304 & IF305 selalu pada hari lain (bukan hari ini) untuk uji validasi jadwal hari kuliah.
    non_today_1 = (today_weekday + 2) % 7
    non_today_2 = (today_weekday + 3) % 7
    if non_today_1 == 0 and today_weekday != 0:
        non_today_1 = (today_weekday + 4) % 7
    if non_today_2 == 0 and today_weekday != 0:
        non_today_2 = (today_weekday + 5) % 7

    schedules_spec = [
        ("IF301", "Kelas A", today_weekday, "08:00", "10:30", "Lab PBO 301", -6.200000, 106.816666, 250.0),
        ("IF302", "Kelas A", today_weekday, "13:00", "15:30", "Ruang R.204", -6.200180, 106.816890, 250.0),
        ("IF303", "Kelas Pagi", 0, "07:00", "09:30", "Lab RPL 201", -6.199820, 106.816420, 250.0),
        ("IF304", "Kelas A", non_today_1, "10:00", "12:30", "Ruang R.305", -6.200310, 106.816510, 250.0),
        ("IF305", "Kelas Pagi", non_today_2, "07:00", "09:30", "Lab Jaringan 104", -6.200120, 106.816210, 250.0),
    ]
    schedules: dict[str, Schedule] = {}
    for code, cls_name, dow, start_t, end_t, room, lat, lng, rad in schedules_spec:
        sch = Schedule(
            course_id=courses[code].id,
            class_name=cls_name,
            day_of_week=dow,
            start_time=start_t,
            end_time=end_t,
            room=room,
            latitude=lat,
            longitude=lng,
            geofence_radius_meters=rad,
            require_geolocation=False,
            is_active=True,
        )
        db.add(sch)
        schedules[code] = sch
    db.flush()

    # 5. Enrollment mahasiswa (tiap mata kuliah punya 8 mahasiswa berbeda agar bisa uji lintas kelas)
    enrollment_map: dict[str, list[str]] = {
        "IF301": ["2024001", "2024002", "2024003", "2024004", "2024005", "2024006", "2024007", "2024008"],
        "IF302": ["2024005", "2024006", "2024007", "2024008", "2024009", "2024010", "2024011", "2024012"],
        "IF303": ["2024001", "2024002", "2024003", "2024004", "2024005", "2024006", "2024007", "2024008"],
        "IF304": ["2024003", "2024004", "2024005", "2024006", "2024007", "2024008", "2024009", "2024010"],
        "IF305": ["2024001", "2024002", "2024003", "2024006", "2024007", "2024009", "2024011", "2024012"],
    }
    for code, nims in enrollment_map.items():
        for nim in nims:
            db.add(Enrollment(student_id=students[nim].id, course_id=courses[code].id, is_active=True))
    db.flush()

    # 6. Sesi presensi historis (6 pertemuan per mata kuliah) & catatan presensi beragam
    # Pola dirancang realistis:
    # - IF303 (Senin 07:00) memiliki tingkat absensi tinggi (~41.7%)
    # - IF305 (jam 07:00) memiliki tingkat absensi moderat-tinggi (~31.2%)
    # - Citra Dewi (2024003), Fajar Nugroho (2024006), Galih Permana (2024007),
    #   Irfan Hakim (2024009), dan Kevin Mahendra (2024011) berisiko (<75%) di beberapa MK.
    H = AttendanceStatus.HADIR.value
    T = AttendanceStatus.TERLAMBAT.value
    A = AttendanceStatus.TIDAK_HADIR.value

    historical_patterns: dict[str, dict[str, list[str]]] = {
        "IF301": {
            "2024001": [H, H, H, H, H, H],       # 100%
            "2024002": [H, H, T, H, H, H],       # 100% (1 terlambat)
            "2024003": [H, A, H, A, T, A],       # 50.0% (<75% warning)
            "2024004": [H, H, H, T, H, A],       # 83.3%
            "2024005": [H, H, H, H, T, H],       # 100%
            "2024006": [A, H, A, T, H, A],       # 50.0% (<75% warning)
            "2024007": [H, T, A, A, H, H],       # 66.7% (<75% warning)
            "2024008": [H, H, H, H, H, T],       # 100%
        },
        "IF302": {
            "2024005": [H, H, H, H, H, H],       # 100%
            "2024006": [H, T, H, H, A, H],       # 83.3%
            "2024007": [A, H, A, H, T, A],       # 50.0% (<75% warning)
            "2024008": [H, H, H, T, H, H],       # 100%
            "2024009": [A, A, H, T, A, H],       # 50.0% (<75% warning)
            "2024010": [H, H, T, H, H, H],       # 100%
            "2024011": [H, A, A, H, T, H],       # 66.7% (<75% warning)
            "2024012": [H, H, H, H, H, T],       # 100%
        },
        "IF303": {  # Senin 07:00 — 20 tidak hadir dari 48 = 41.67% absensi!
            "2024001": [H, H, T, H, H, H],       # 100%
            "2024002": [T, H, A, T, H, A],       # 66.7% (<75%)
            "2024003": [A, A, A, T, A, A],       # 16.7% (<75% — sangat sering absent Senin)
            "2024004": [H, A, H, H, T, A],       # 66.7% (<75%)
            "2024005": [H, H, H, T, H, H],       # 100%
            "2024006": [A, A, T, A, A, H],       # 33.3% (<75% — sering absent Senin)
            "2024007": [A, T, A, A, A, H],       # 33.3% (<75% — sering absent Senin)
            "2024008": [H, A, H, H, A, T],       # 66.7% (<75%)
        },
        "IF304": {
            "2024003": [H, H, H, T, H, H],       # 100%
            "2024004": [H, H, H, H, H, H],       # 100%
            "2024005": [H, H, T, H, H, H],       # 100%
            "2024006": [H, T, H, A, H, H],       # 83.3%
            "2024007": [H, H, A, H, T, A],       # 66.7% (<75%)
            "2024008": [H, H, H, H, H, H],       # 100%
            "2024009": [A, H, A, H, H, T],       # 66.7% (<75%)
            "2024010": [H, H, H, H, T, H],       # 100%
        },
        "IF305": {  # Jam 07:00 — 15 tidak hadir dari 48 = 31.25% absensi
            "2024001": [H, H, H, T, H, H],       # 100%
            "2024002": [H, T, H, A, H, H],       # 83.3%
            "2024003": [A, H, A, T, A, H],       # 50.0% (<75%)
            "2024006": [A, T, A, H, A, H],       # 50.0% (<75%)
            "2024007": [A, A, H, A, T, H],       # 50.0% (<75%)
            "2024009": [H, A, A, T, A, H],       # 50.0% (<75%)
            "2024011": [A, H, A, H, A, T],       # 50.0% (<75%)
            "2024012": [H, H, H, H, T, H],       # 100%
        },
    }

    topics_by_course: dict[str, list[str]] = {
        "IF301": [
            "Konsep OOP & Enkapsulasi",
            "Inheritance & Polymorphism",
            "Abstract Class & Interface",
            "SOLID Principles",
            "Design Pattern: Strategy & Factory",
            "Exception Handling & Clean Service",
        ],
        "IF302": [
            "Query Optimization & Indexing",
            "Transaction & ACID Compliance",
            "Concurrency Control & Locking",
            "Database Partitioning",
            "NoSQL vs Relational Modeling",
            "Backup & Recovery Strategy",
        ],
        "IF303": [
            "SDLC & Agile Methodology",
            "Requirement Engineering",
            "UML & Arsitektur Perangkat Lunak",
            "Test-Driven Development",
            "CI/CD & Release Management",
            "Software Quality Assurance",
        ],
        "IF304": [
            "Search Algorithms & Heuristics",
            "Knowledge Representation",
            "Probabilistic Reasoning",
            "Supervised Learning",
            "Neural Networks Dasar",
            "Evaluation Metrics & Bias",
        ],
        "IF305": [
            "Dasar Kriptografi Simetris",
            "Public Key Infrastructure & TLS",
            "Autentikasi JWT & OAuth2",
            "Firewall & IDS/IPS",
            "Keamanan API & Rate Limiting",
            "Audit Keamanan Sistem",
        ],
    }

    total_sessions = 0
    total_attendances = 0

    for code, student_patterns in historical_patterns.items():
        sch = schedules[code]
        start_hour, start_min = map(int, sch.start_time.split(":"))
        for idx in range(6):
            meeting_num = idx + 1
            weeks_ago = 6 - idx
            sess_date = _past_date_for_weekday(today_date, sch.day_of_week, weeks_ago)
            local_start = datetime(
                sess_date.year, sess_date.month, sess_date.day, start_hour, start_min, tzinfo=tz
            )
            utc_start = local_start.astimezone(timezone.utc)
            utc_exp = utc_start + timedelta(minutes=15)

            session_identifier = f"SES-{code}-P{meeting_num:02d}-{sess_date.strftime('%Y%m%d')}"
            jti = uuid.uuid4().hex
            payload = {
                "schedule_id": sch.id,
                "session_id": session_identifier,
                "jti": jti,
                "generated_at": utc_start.isoformat(),
                "expires_at": utc_exp.isoformat(),
                "iat": int(utc_start.timestamp()),
                "exp": int(utc_exp.timestamp()),
            }
            token = jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)

            session_obj = AttendanceSession(
                session_identifier=session_identifier,
                schedule_id=sch.id,
                meeting_number=meeting_num,
                session_date=sess_date,
                topic=topics_by_course[code][idx],
                active_token_jti=jti,
                active_token=token,
                session_started_at=utc_start,
                qr_generated_at=utc_start,
                qr_expires_at=utc_exp,
                present_window_minutes=15,
                late_window_minutes=30,
                is_active=False,  # Sesi historis sudah selesai
            )
            db.add(session_obj)
            db.flush()
            total_sessions += 1

            for stu_idx, (nim, statuses) in enumerate(student_patterns.items()):
                st_value = statuses[idx]
                if st_value == H:
                    scan_offset = 2 + (stu_idx % 10)
                    notes = "Presensi tepat waktu via QR Code"
                elif st_value == T:
                    scan_offset = 17 + (stu_idx % 10)
                    notes = "Presensi terlambat (15-30 menit)"
                else:
                    scan_offset = 35
                    notes = "Tidak melakukan presensi pada sesi ini"

                att = Attendance(
                    student_id=students[nim].id,
                    student_nim=nim,
                    schedule_id=sch.id,
                    session_id=session_obj.id,
                    session_identifier=session_identifier,
                    scanned_at=utc_start + timedelta(minutes=scan_offset),
                    status=st_value,
                    latitude=sch.latitude if st_value != A else None,
                    longitude=sch.longitude if st_value != A else None,
                    distance_meters=round(8.0 + (stu_idx * 4.5), 1) if st_value != A else None,
                    geolocation_status="verified" if st_value != A else "not_provided",
                    notes=notes,
                )
                db.add(att)
                total_attendances += 1

    # Tambahkan beberapa audit log contoh
    db.add(
        ScanAuditLog(
            nim="2024001",
            schedule_id=schedules["IF301"].id,
            session_identifier="DEMO-INIT",
            client_ip="127.0.0.1",
            outcome_status="hadir",
            error_code=None,
            message="Inisialisasi data demo presensi berhasil",
        )
    )
    db.commit()

    return {
        "seeded": 1,
        "lecturers": len(lecturers),
        "students": len(students),
        "courses": len(courses),
        "schedules": len(schedules),
        "sessions": total_sessions,
        "attendances": total_attendances,
    }
