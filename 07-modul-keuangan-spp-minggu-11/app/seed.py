from __future__ import annotations

from datetime import date, datetime, timedelta
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import (
    Billing,
    PaymentMethod,
    SemesterConfig,
    Student,
    User,
)
from app.security import hash_password
from app.services.billing_service import BillingService
from app.services.payment_service import PaymentService
from app.services.reminder_service import ReminderService


def _months_ago_datetime(months_back: int, day: int = 12, hour: int = 10) -> datetime:
    """Menghitung tanggal pembayaran realistis beberapa bulan sebelum hari ini."""
    today = date.today()
    year = today.year
    month = today.month - months_back
    while month <= 0:
        month += 12
        year -= 1
    safe_day = min(day, 28)
    if months_back == 0:
        safe_day = max(1, min(day, today.day))
    return datetime(year, month, safe_day, hour, 15, 0)


def seed_demo_data(db: Session, *, force: bool = False) -> dict[str, int]:
    """Mengisi data demo realistis untuk menguji seluruh fitur Modul Keuangan SPP."""
    existing_students = db.execute(select(Student)).scalars().all()
    if existing_students and not force:
        return {"seeded": 0, "existing_students": len(existing_students)}

    # 1. Metode Pembayaran
    methods_data = [
        ("VA_BCA", "Virtual Account BCA", "Pembayaran otomatis via BCA Virtual Account (real-time)"),
        ("VA_BNI", "Virtual Account BNI", "Pembayaran otomatis via BNI Virtual Account (real-time)"),
        ("QRIS", "QRIS Nasional", "Scan QRIS dari seluruh aplikasi bank & e-wallet"),
        ("EWALLET_GOPAY", "GoPay / E-Wallet", "Pembayaran instan via GoPay, OVO, atau Dana"),
        ("BANK_TRANSFER", "Transfer Bank Mandiri", "Transfer antarbank melalui rekening resmi kampus"),
        ("CASH_TELLER", "Loket Keuangan Kampus", "Pembayaran langsung melalui loket administrasi keuangan"),
    ]
    for code, name, desc in methods_data:
        exists = db.execute(
            select(PaymentMethod).where(PaymentMethod.code == code)
        ).scalar_one_or_none()
        if exists is None:
            db.add(PaymentMethod(code=code, name=name, description=desc, is_active=True))
    db.commit()

    # 2. Konfigurasi Semester (dinamis terhadap hari ini agar skenario overdue & H-2 selalu akurat)
    today = date.today()
    sem_prev_start = today - timedelta(days=145)   # due_date = today - 131 hari (>2 bulan overdue!)
    sem_curr_start = today - timedelta(days=12)    # due_date = today + 2 hari (masuk H-3 reminder!)

    billing_service = BillingService(db)
    billing_service.upsert_semester_config(
        code="2025-2",
        name="Genap 2025/2026",
        start_date=sem_prev_start,
        due_days=14,
        is_current=False,
    )
    billing_service.upsert_semester_config(
        code="2026-1",
        name="Ganjil 2026/2027",
        start_date=sem_curr_start,
        due_days=14,
        is_current=True,
    )

    # 3. Data Mahasiswa (Teknik: Rp5.000.000, Ekonomi: Rp4.000.000; 13 aktif + 1 cuti non-aktif)
    students_data = [
        # Teknik
        ("2301001", "Budi Santoso", "budi.santoso@student.kampus.ac.id", "Teknik", 2023, True),
        ("2301002", "Andi Pratama", "andi.pratama@student.kampus.ac.id", "Teknik", 2023, True),
        ("2301003", "Citra Dewi Lestari", "citra.dewi@student.kampus.ac.id", "Teknik", 2023, True),
        ("2301004", "Dimas Saputra", "dimas.saputra@student.kampus.ac.id", "Teknik", 2023, True),
        ("2301005", "Eka Putri Wulandari", "eka.putri@student.kampus.ac.id", "Teknik", 2024, True),
        ("2301006", "Fajar Nugroho", "fajar.nugroho@student.kampus.ac.id", "Teknik", 2024, True),
        ("2301007", "Gilang Ramadhan", "gilang.ramadhan@student.kampus.ac.id", "Teknik", 2022, False),
        # Ekonomi
        ("2302001", "Sari Rahmawati", "sari.rahmawati@student.kampus.ac.id", "Ekonomi", 2023, True),
        ("2302002", "Hendra Wijaya", "hendra.wijaya@student.kampus.ac.id", "Ekonomi", 2023, True),
        ("2302003", "Intan Permatasari", "intan.permata@student.kampus.ac.id", "Ekonomi", 2023, True),
        ("2302004", "Joko Susilo", "joko.susilo@student.kampus.ac.id", "Ekonomi", 2024, True),
        ("2302005", "Kartika Sari", "kartika.sari@student.kampus.ac.id", "Ekonomi", 2024, True),
        ("2302006", "Lukman Hakim", "lukman.hakim@student.kampus.ac.id", "Ekonomi", 2024, True),
        ("2302007", "Maya Anggraini", "maya.anggraini@student.kampus.ac.id", "Ekonomi", 2023, True),
    ]
    for nim, nama, email, prodi, angkatan, active in students_data:
        if db.execute(select(Student).where(Student.nim == nim)).scalar_one_or_none() is None:
            db.add(
                Student(
                    nim=nim,
                    nama=nama,
                    email=email,
                    program_studi=prodi,
                    angkatan=angkatan,
                    is_active=active,
                )
            )
    db.commit()

    # 4. Akun Pengguna (Admin Keuangan + Mahasiswa)
    if db.execute(select(User).where(User.username == "admin")).scalar_one_or_none() is None:
        db.add(
            User(
                username="admin",
                password_hash=hash_password("admin123"),
                full_name="Administrator Keuangan",
                role="admin",
                student_nim=None,
                is_active=True,
            )
        )
    for nim, nama, *_ in students_data:
        if db.execute(select(User).where(User.username == nim)).scalar_one_or_none() is None:
            db.add(
                User(
                    username=nim,
                    password_hash=hash_password("mhs123"),
                    full_name=nama,
                    role="mahasiswa",
                    student_nim=nim,
                    is_active=True,
                )
            )
    db.commit()

    # 5. Generate tagihan untuk 2 semester: 2025-2 & 2026-1
    billing_service.generate_billing("2025-2")
    billing_service.generate_billing("2026-1")

    # Buat 1 tagihan khusus overdue < 2 bulan (~25 hari terlambat) untuk variasi reminder 'overdue'
    b_joko_prev = db.execute(
        select(Billing).where(Billing.nim == "2302004", Billing.semester == "2025-2")
    ).scalar_one_or_none()
    if b_joko_prev:
        b_joko_prev.due_date = today - timedelta(days=25)
        db.commit()

    def get_billing_id(nim: str, semester: str) -> int:
        b = db.execute(
            select(Billing).where(Billing.nim == nim, Billing.semester == semester)
        ).scalar_one()
        return b.id

    # 6. Catat riwayat pembayaran realistis tersebar di 6 bulan terakhir (untuk tren grafik bulanan)
    payment_service = PaymentService(db)
    demo_payments = [
        # --- Semester 2025-2 (bulan -5 s.d -2) ---
        ("2301001", "2025-2", 5_000_000, "VA_BCA", "TRX-SEED-001", "webhook", _months_ago_datetime(5, 10, 9)),
        ("2301003", "2025-2", 5_000_000, "VA_BNI", "TRX-SEED-002", "webhook", _months_ago_datetime(5, 14, 11)),
        ("2302001", "2025-2", 4_000_000, "QRIS", "TRX-SEED-003", "webhook", _months_ago_datetime(4, 8, 13)),
        ("2301005", "2025-2", 5_000_000, "VA_BCA", "TRX-SEED-004", "webhook", _months_ago_datetime(4, 18, 15)),
        ("2302002", "2025-2", 4_000_000, "BANK_TRANSFER", "TRX-SEED-005", "manual", _months_ago_datetime(3, 7, 10)),
        ("2301006", "2025-2", 5_000_000, "EWALLET_GOPAY", "TRX-SEED-006", "webhook", _months_ago_datetime(3, 21, 14)),
        ("2302005", "2025-2", 4_000_000, "VA_BNI", "TRX-SEED-007", "webhook", _months_ago_datetime(2, 9, 16)),
        ("2302006", "2025-2", 4_000_000, "CASH_TELLER", "TRX-SEED-008", "manual", _months_ago_datetime(2, 17, 11)),
        # Dimas (2301004) hanya mencicil Rp1.000.000 untuk 2025-2 -> tetap overdue > 2 bulan!
        ("2301004", "2025-2", 1_000_000, "BANK_TRANSFER", "TRX-SEED-009", "manual", _months_ago_datetime(3, 25, 12)),
        # --- Semester 2026-1 (bulan -1 & bulan ini) ---
        ("2301001", "2026-1", 5_000_000, "VA_BCA", "TRX-SEED-010", "webhook", _months_ago_datetime(1, 22, 9)),
        ("2302001", "2026-1", 4_000_000, "QRIS", "TRX-SEED-011", "webhook", _months_ago_datetime(1, 25, 14)),
        ("2301005", "2026-1", 5_000_000, "VA_BNI", "TRX-SEED-012", "webhook", _months_ago_datetime(0, 5, 10)),
        ("2302005", "2026-1", 4_000_000, "EWALLET_GOPAY", "TRX-SEED-013", "webhook", _months_ago_datetime(0, 10, 13)),
        # Partial payments di semester 2026-1
        ("2301003", "2026-1", 2_500_000, "VA_BCA", "TRX-SEED-014", "manual", _months_ago_datetime(0, 14, 11)),
        ("2302002", "2026-1", 1_500_000, "QRIS", "TRX-SEED-015", "webhook", _months_ago_datetime(0, 18, 15)),
        ("2302007", "2026-1", 2_000_000, "CASH_TELLER", "TRX-SEED-016", "manual", _months_ago_datetime(0, 20, 10)),
    ]

    for nim, sem, amt, method, tx_id, source, pdate in demo_payments:
        b_id = get_billing_id(nim, sem)
        payment_service.process_payment(
            billing_id=b_id,
            amount=amt,
            method=method,
            transaction_id=tx_id,
            source=source,
            notes=f"Pembayaran SPP Semester {sem}",
            payment_date=pdate,
            as_of=pdate.date(),
        )

    # 7. Evaluasi denda keterlambatan & status overdue saat ini
    billing_service.apply_late_penalties(as_of=today)

    # 8. Jalankan automatic reminder agar log reminder langsung terisi (before_due, overdue, overdue_2_months)
    ReminderService(db).run_scheduled_reminders(as_of=today)

    return {
        "seeded": 1,
        "students": len(students_data),
        "payments": len(demo_payments),
    }
