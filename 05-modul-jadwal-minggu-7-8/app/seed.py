"""Database Seeder: >=10 rooms, >=15 lecturers, >=40 schedules (including deliberate conflicts), classes, students, and KRS details."""

from __future__ import annotations

import json
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.algorithms.conflict_detector import detect_schedule_conflict
from app.database import Base, SessionLocal, engine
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


def seed_database(db: Session, reset: bool = True) -> dict[str, int]:
    """Populate database with rich academic dataset and deliberate schedule conflicts."""
    if reset:
        db.execute(delete(AiLog))
        db.execute(delete(OutboxEvent))
        db.execute(delete(Notification))
        db.execute(delete(KrsChangeHistory))
        db.execute(delete(KrsDetail))
        db.execute(delete(Schedule))
        db.execute(delete(Student))
        db.execute(delete(CourseClass))
        db.execute(delete(Lecturer))
        db.execute(delete(Room))
        db.commit()

    # 1. Seed 12 Rooms (>= 10 required)
    rooms_data = [
        ("A101", "Ruang Kuliah A101", "Gedung A", 45, "Teori", "Proyektor, AC, Papan Tulis"),
        ("A102", "Ruang Kuliah A102", "Gedung A", 40, "Teori", "Proyektor, AC"),
        ("A103", "Ruang Kuliah A103", "Gedung A", 50, "Teori", "Proyektor, AC, Sound System"),
        ("A201", "Ruang Kuliah A201", "Gedung A", 35, "Teori", "Proyektor, AC"),
        ("A202", "Ruang Kuliah A202", "Gedung A", 60, "Teori", "Smart TV, AC, Audio"),
        ("B101", "Lab Pemrograman 1", "Gedung B", 40, "Laboratorium", "40 PC, Proyektor, AC"),
        ("B102", "Lab Basis Data", "Gedung B", 35, "Laboratorium", "35 PC, Proyektor, AC"),
        ("B201", "Lab Jaringan & Keamanan", "Gedung B", 30, "Laboratorium", "30 PC, Cisco Rack, AC"),
        ("B202", "Lab AI & Data Science", "Gedung B", 45, "Laboratorium", "45 Workstation GPU, AC"),
        ("C101", "Ruang Seminar C101", "Gedung C", 80, "Seminar", "Dual Proyektor, Sound System"),
        ("C102", "Ruang Kuliah C102", "Gedung C", 55, "Teori", "Proyektor, AC"),
        ("AUD1", "Auditorium Utama", "Gedung D", 120, "Auditorium", "Panggung, Proyektor LED, Audio"),
    ]
    rooms: list[Room] = []
    for code, name, building, cap, rtype, fac in rooms_data:
        r = Room(
            code=code,
            name=name,
            building=building,
            capacity=cap,
            room_type=rtype,
            facilities=fac,
        )
        db.add(r)
        rooms.append(r)
    db.flush()

    # 2. Seed 16 Lecturers (>= 15 required)
    lecturers_data = [
        ("0010018001", "Dr. Akhmad Daniel Sembiring, M.Kom.", "akhmad.sembiring@kampus.ac.id", "0812100001", "Teknik Informatika"),
        ("0010028102", "Prof. Dr. Budi Santoso, M.Sc.", "budi.santoso@kampus.ac.id", "0812100002", "Teknik Informatika"),
        ("0010038203", "Dr. Citra Lestari, M.T.", "citra.lestari@kampus.ac.id", "0812100003", "Sistem Informasi"),
        ("0010048304", "Dedi Kurniawan, M.Kom.", "dedi.kurniawan@kampus.ac.id", "0812100004", "Teknik Informatika"),
        ("0010058405", "Eka Putri Wulandari, M.Cs.", "eka.wulandari@kampus.ac.id", "0812100005", "Ilmu Komputer"),
        ("0010068506", "Dr. Fajar Nugroho, M.T.", "fajar.nugroho@kampus.ac.id", "0812100006", "Teknik Elektro"),
        ("0010078607", "Gita Permata Sari, M.Kom.", "gita.permata@kampus.ac.id", "0812100007", "Sistem Informasi"),
        ("0010088708", "Hendra Wijaya, M.Sc.", "hendra.wijaya@kampus.ac.id", "0812100008", "Teknik Informatika"),
        ("0010098809", "Indra Pratama, M.Kom.", "indra.pratama@kampus.ac.id", "0812100009", "Sains Data"),
        ("0010108910", "Dr. Kartika Dewi, M.Si.", "kartika.dewi@kampus.ac.id", "0812100010", "Matematika"),
        ("0010119011", "Lukman Hakim, M.T.", "lukman.hakim@kampus.ac.id", "0812100011", "Teknik Informatika"),
        ("0010129112", "Maya Anggraini, M.Kom.", "maya.anggraini@kampus.ac.id", "0812100012", "Sistem Informasi"),
        ("0010139213", "Nugraha Saputra, M.Cs.", "nugraha.saputra@kampus.ac.id", "0812100013", "Keamanan Siber"),
        ("0010149314", "Dr. Olivia Rahmawati, M.T.", "olivia.rahmawati@kampus.ac.id", "0812100014", "Sains Data"),
        ("0010159415", "Prasetyo Utomo, M.Kom.", "prasetyo.utomo@kampus.ac.id", "0812100015", "Teknik Informatika"),
        ("0010169516", "Rina Kusuma, M.Sc.", "rina.kusuma@kampus.ac.id", "0812100016", "Matematika"),
    ]
    lecturers: list[Lecturer] = []
    for nidn, name, email, phone, dept in lecturers_data:
        l = Lecturer(nidn=nidn, name=name, email=email, phone=phone, department=dept)
        db.add(l)
        lecturers.append(l)
    db.flush()

    # 3. Seed 24 Classes
    classes_data = [
        ("IF201-A", "IF201", "Pemrograman Berorientasi Objek", "A", 3, 3, 40, 0),
        ("IF201-B", "IF201", "Pemrograman Berorientasi Objek", "B", 3, 3, 38, 0),
        ("MTK101-A", "MTK101", "Kalkulus I", "A", 3, 1, 40, 9),
        ("MTK101-B", "MTK101", "Kalkulus I", "B", 3, 1, 42, 15),
        ("IF202-A", "IF202", "Struktur Data & Algoritma", "A", 3, 3, 38, 1),
        ("IF202-B", "IF202", "Struktur Data & Algoritma", "B", 3, 3, 35, 1),
        ("IF203-A", "IF203", "Basis Data Relasional", "A", 3, 3, 34, 2),
        ("IF203-B", "IF203", "Basis Data Relasional", "B", 3, 3, 32, 2),
        ("IF301-A", "IF301", "Rekayasa Perangkat Lunak", "A", 3, 5, 42, 3),
        ("IF301-B", "IF301", "Rekayasa Perangkat Lunak", "B", 3, 5, 36, 3),
        ("IF302-A", "IF302", "Kecerdasan Buatan", "A", 3, 5, 44, 4),
        ("IF302-B", "IF302", "Kecerdasan Buatan", "B", 3, 5, 40, 4),
        ("IF204-A", "IF204", "Jaringan Komputer", "A", 3, 4, 28, 5),
        ("IF204-B", "IF204", "Jaringan Komputer", "B", 3, 4, 30, 5),
        ("SI201-A", "SI201", "Analisis & Perancangan Sistem", "A", 3, 4, 36, 6),
        ("IF303-A", "IF303", "Sistem Operasi", "A", 3, 4, 39, 7),
        ("IF303-B", "IF303", "Sistem Operasi", "B", 3, 4, 35, 7),
        ("SD301-A", "SD301", "Pembelajaran Mesin", "A", 3, 5, 40, 8),
        ("IF304-A", "IF304", "Pemrograman Web Lanjut", "A", 3, 5, 38, 10),
        ("SI302-A", "SI302", "Manajemen Proyek TI", "A", 2, 6, 48, 11),
        ("KS301-A", "KS301", "Keamanan Informasi", "A", 3, 6, 28, 12),
        ("SD302-A", "SD302", "Visualisasi Data", "A", 3, 5, 35, 13),
        ("IF401-A", "IF401", "Komputasi Awan", "A", 3, 7, 36, 14),
        ("IF101-A", "IF101", "Pengantar Ilmu Komputer", "A", 2, 1, 75, 1),
    ]
    classes: list[CourseClass] = []
    for code, ccode, cname, cls_name, sks, sem, enrolled, l_idx in classes_data:
        c = CourseClass(
            code=code,
            course_code=ccode,
            course_name=cname,
            class_name=cls_name,
            sks=sks,
            semester=sem,
            enrolled_students=enrolled,
            lecturer_id=lecturers[l_idx].id,
        )
        db.add(c)
        classes.append(c)
    db.flush()

    # 4. Seed 45 Students & 135 KRS details (linked via kelas_id)
    first_names = [
        "Adi", "Bima", "Citra", "Dina", "Eko", "Farah", "Gilang", "Hana", "Irfan",
        "Joko", "Kirana", "Lutfi", "Mira", "Nadia", "Omar", "Putri", "Qori", "Raka",
        "Sinta", "Taufik", "Ulfa", "Vino", "Winda", "Yoga", "Zahra", "Arif", "Bella",
        "Cahya", "Dimas", "Elsa", "Fikri", "Gina", "Haris", "Intan", "Kevin", "Laras",
        "Malik", "Nisa", "Pandu", "Rizky", "Salma", "Tegar", "Vania", "Wahyu", "Yuni",
    ]
    last_names = [
        "Pratama", "Sari", "Wibowo", "Nugroho", "Putri", "Ramadhan", "Kusuma", "Hidayat",
        "Saputra", "Aulia", "Permana", "Rahmawati", "Mahendra", "Puspita", "Fauzan",
    ]
    students: list[Student] = []
    for i, fname in enumerate(first_names):
        lname = last_names[i % len(last_names)]
        nim = f"202410{1001 + i}"
        s = Student(
            nim=nim,
            name=f"{fname} {lname}",
            email=f"{fname.lower()}.{lname.lower()}{i+1}@student.kampus.ac.id",
            phone=f"0856{200000 + i}",
            major="Teknik Informatika" if i % 3 != 2 else "Sistem Informasi",
            semester=3 if i % 2 == 0 else 5,
        )
        db.add(s)
        students.append(s)
    db.flush()

    krs_count = 0
    for idx, st in enumerate(students):
        # Each student enrolls in 3 classes (guaranteeing every class has real KRS students!)
        chosen_class_indices = [
            idx % len(classes),
            (idx + 5) % len(classes),
            (idx + 11) % len(classes),
        ]
        for c_idx in dict.fromkeys(chosen_class_indices):
            krs = KrsDetail(
                student_id=st.id,
                kelas_id=classes[c_idx].id,
                academic_year="2026/2027-Ganjil",
                status="ACTIVE",
            )
            db.add(krs)
            krs_count += 1
    db.flush()

    # 5. Seed 46 Schedules (>= 40 required): 41 clean non-overlapping + 5 deliberate conflicts
    # Tuple format: (day, start, end, room_idx, lecturer_idx, class_idx, notes)
    clean_schedules = [
        # Senin
        ("Senin", "08:00", "10:00", 0, 9, 2, "Kalkulus I - Kelas A (PDF Scenario)"),
        ("Senin", "08:00", "10:00", 2, 0, 0, "PBO Kelas A"),
        ("Senin", "08:00", "10:00", 5, 1, 4, "Struktur Data A"),
        ("Senin", "10:00", "12:00", 0, 2, 6, "Basis Data A"),
        ("Senin", "10:00", "12:00", 4, 3, 8, "RPL Kelas A"),
        ("Senin", "10:00", "12:00", 8, 4, 10, "Kecerdasan Buatan A"),
        ("Senin", "13:00", "15:00", 7, 5, 12, "Jaringan Komputer A"),
        ("Senin", "13:00", "15:00", 1, 6, 14, "Analisis & Perancangan Sistem"),
        ("Senin", "15:00", "17:00", 2, 7, 15, "Sistem Operasi A"),
        # Selasa
        ("Selasa", "08:00", "10:00", 1, 0, 1, "PBO Kelas B"),
        ("Selasa", "08:00", "10:00", 2, 15, 3, "Kalkulus I - Kelas B"),
        ("Selasa", "08:00", "10:00", 6, 2, 7, "Basis Data B"),
        ("Selasa", "10:00", "12:00", 5, 1, 5, "Struktur Data B"),
        ("Selasa", "10:00", "12:00", 8, 8, 17, "Pembelajaran Mesin A"),
        ("Selasa", "13:00", "15:00", 0, 10, 18, "Pemrograman Web Lanjut A"),
        ("Selasa", "13:00", "15:00", 10, 11, 19, "Manajemen Proyek TI"),
        ("Selasa", "15:00", "17:00", 7, 12, 20, "Keamanan Informasi A"),
        # Rabu
        ("Rabu", "08:00", "10:00", 4, 3, 9, "RPL Kelas B"),
        ("Rabu", "08:00", "10:00", 8, 4, 11, "Kecerdasan Buatan B"),
        ("Rabu", "08:00", "10:00", 9, 1, 23, "Pengantar Ilmu Komputer"),
        ("Rabu", "10:00", "12:00", 7, 5, 13, "Jaringan Komputer B"),
        ("Rabu", "10:00", "12:00", 1, 7, 16, "Sistem Operasi B"),
        ("Rabu", "13:00", "15:00", 6, 13, 21, "Visualisasi Data A"),
        ("Rabu", "13:00", "15:00", 2, 14, 22, "Komputasi Awan A"),
        ("Rabu", "15:00", "17:00", 0, 9, 2, "Asistensi Kalkulus I A"),
        # Kamis
        ("Kamis", "08:00", "10:00", 5, 0, 0, "Praktikum PBO A"),
        ("Kamis", "08:00", "10:00", 6, 2, 6, "Praktikum Basis Data A"),
        ("Kamis", "08:00", "10:00", 10, 11, 19, "Responsi Manajemen Proyek TI"),
        ("Kamis", "10:00", "12:00", 5, 0, 1, "Praktikum PBO B"),
        ("Kamis", "10:00", "12:00", 8, 8, 17, "Praktikum Pembelajaran Mesin"),
        ("Kamis", "13:00", "15:00", 7, 12, 20, "Praktikum Keamanan Informasi"),
        ("Kamis", "13:00", "15:00", 4, 14, 22, "Praktikum Komputasi Awan"),
        ("Kamis", "15:00", "17:00", 2, 6, 14, "Tutorial Analisis Sistem"),
        # Jumat
        ("Jumat", "08:00", "10:00", 0, 10, 18, "Praktikum Pemrograman Web"),
        ("Jumat", "08:00", "10:00", 3, 13, 21, "Studio Visualisasi Data"),
        ("Jumat", "08:00", "10:00", 11, 1, 23, "Kuliah Umum Pengantar Ilmu Komputer"),
        ("Jumat", "10:00", "11:30", 1, 15, 3, "Tutorial Kalkulus I B"),
        ("Jumat", "13:30", "15:30", 4, 3, 8, "Diskusi Kasus RPL A"),
        ("Jumat", "13:30", "15:30", 8, 4, 10, "Lab Kecerdasan Buatan A"),
        # Sabtu
        ("Sabtu", "08:00", "10:00", 9, 7, 15, "Workshop Sistem Operasi"),
        ("Sabtu", "10:00", "12:00", 10, 5, 12, "Workshop Jaringan Komputer"),
    ]

    # Deliberate conflicts inserted directly for testing & demonstrating Conflict Detection + AI Rescheduling
    deliberate_conflicts = [
        # Conflict 1 (ROOM CONFLICT): Senin 08:30-10:30 di A101 -> overlaps Kalkulus I (Senin 08:00-10:00, A101)
        ("Senin", "08:30", "10:30", 0, 13, 21, "[BENTROK SENGAJA #1] Room Conflict di A101 dengan Kalkulus I"),
        # Conflict 2 (LECTURER CONFLICT): Selasa 08:30-10:30 Dosen Dr. Akhmad Daniel Sembiring (idx 0) -> overlaps PBO B (Selasa 08:00-10:00)
        ("Selasa", "08:30", "10:30", 4, 0, 8, "[BENTROK SENGAJA #2] Lecturer Conflict - Dr. Akhmad Daniel Sembiring"),
        # Conflict 3 (ROOM CONFLICT): Rabu 09:00-11:00 di B202 (idx 8) -> overlaps Kecerdasan Buatan B (Rabu 08:00-10:00, B202)
        ("Rabu", "09:00", "11:00", 8, 10, 18, "[BENTROK SENGAJA #3] Room Conflict di Lab AI B202"),
        # Conflict 4 (LECTURER CONFLICT): Kamis 09:00-11:00 Dosen Dr. Citra Lestari (idx 2) -> overlaps Praktikum Basis Data A (Kamis 08:00-10:00)
        ("Kamis", "09:00", "11:00", 2, 2, 7, "[BENTROK SENGAJA #4] Lecturer Conflict - Dr. Citra Lestari"),
        # Conflict 5 (ROOM + LECTURER CONFLICT): Jumat 08:30-10:30 di A101 (idx 0) & Dosen Lukman Hakim (idx 10) -> overlaps Praktikum Web (Jumat 08:00-10:00)
        ("Jumat", "08:30", "10:30", 0, 10, 17, "[BENTROK SENGAJA #5] Room + Lecturer Conflict ganda di A101"),
    ]

    all_sched_tuples = clean_schedules + deliberate_conflicts
    schedule_objs: list[Schedule] = []
    for day, st, et, r_idx, l_idx, c_idx, notes in all_sched_tuples:
        sc = Schedule(
            day=day,
            start_time=st,
            end_time=et,
            room_id=rooms[r_idx].id,
            lecturer_id=lecturers[l_idx].id,
            class_id=classes[c_idx].id,
            status="ACTIVE",
            notes=notes,
        )
        db.add(sc)
        schedule_objs.append(sc)
    db.flush()

    # Create initial audit notification summarizing seeded state
    db.add(
        Notification(
            event_type="SYSTEM_SEEDED",
            recipient_role="ADMIN",
            recipient_id=0,
            recipient_name="Admin Akademik",
            recipient_contact="admin.akademik@kampus.ac.id",
            channel="PUSH",
            title="[Sistem] Data Awal Penjadwalan Semester 2026/2027 Dimuat",
            message=(
                f"Seeder berhasil memuat {len(rooms)} ruangan, {len(lecturers)} dosen, "
                f"{len(classes)} kelas, {len(students)} mahasiswa, {krs_count} KRS, "
                f"dan {len(schedule_objs)} jadwal (termasuk 5 jadwal bentrok untuk pengujian)."
            ),
            affected_parties_json=json.dumps({"admin": ["Admin Akademik"]}),
            is_read=False,
        )
    )

    db.commit()

    # Verify conflicts actually exist right after seeding
    seeded_conflicts = detect_schedule_conflict(schedule_objs, method="sweep")
    return {
        "rooms": len(rooms),
        "lecturers": len(lecturers),
        "classes": len(classes),
        "students": len(students),
        "krs_details": krs_count,
        "schedules": len(schedule_objs),
        "seeded_conflicts_detected": len(seeded_conflicts),
    }


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        summary = seed_database(db, reset=True)
        print("Seeding selesai:", json.dumps(summary, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
