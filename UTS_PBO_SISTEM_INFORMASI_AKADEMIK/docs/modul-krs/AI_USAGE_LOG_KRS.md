# AI Usage Log – Tugas Minggu 5–6 (Modul KRS)

## Sesi 1 – Perancangan Database Schema & Migrasi Alembic
- **Prompt yang Digunakan**: Merancang 5 tabel SQLAlchemy 2.0 (`matakuliah`, `krs`, `krs_detail`, `prerequisite`, `skala_nilai`) yang terhubung dengan `calon_mahasiswa.nim` dari modul PMB.
- **Bagian Kode yang Dibantu AI**: Model SQLAlchemy 2.0 di `app/models/krs.py` dan skrip migrasi `alembic/versions/20261120_0003_add_krs_tables.py`.
- **Revisi yang Dilakukan Mahasiswa**: Menyesuaikan relasi foreign key `krs.nim` ke `calon_mahasiswa.nim` dan mengeksekusi migrasi pada SQLite via `python -m alembic upgrade head`.
- **Hasil Pengujian**: Tabel berhasil terbentuk dan data awal terisi via `seed_krs_data()`.
- **Evaluasi Hasil Bantuan AI**: Skema normalisasi 5 tabel berjalan baik dan mencegah double enrollment melalui `UniqueConstraint`.

## Sesi 2 – Implementasi KRSManager, Chain of Responsibility, & State Machine
- **Prompt yang Digunakan**: Implementasi `KRSManager`, 4 validator berantai (`DuplicateValidator`, `SKSValidator`, `ConflictValidator`, `PrerequisiteValidator`), `KRSStatus` state machine, dan endpoint REST API FastAPI.
- **Bagian Kode yang Dibantu AI**: `app/validators/krs_validators.py`, `app/services/krs_state.py`, `app/services/krs_service.py`, `app/schemas/krs.py`, dan `app/routes/krs.py`.
- **Revisi yang Dilakukan Mahasiswa**: Mengintegrasikan seluruh router ke `app/main.py` dan memverifikasi transaksi database dengan `BEGIN IMMEDIATE` + `rollback()`.
- **Hasil Pengujian**: Seluruh skenario validasi dan perpindahan status berjalan sesuai aturan.
- **Evaluasi Hasil Bantuan AI**: Pemisahan tanggung jawab antara validator, state machine, dan service membuat kode mudah dibaca dan dipelihara.

## Sesi 3 – Complex SQL Query, Hypothesis Testing (1.000 Contoh), & Dokumentasi
- **Prompt yang Digunakan**: Membuat query prasyarat dengan `NOT EXISTS` + `EXPLAIN QUERY PLAN`, unit/integration test dengan `pytest`, dan property-based test 1.000 contoh menggunakan `hypothesis`.
- **Bagian Kode yang Dibantu AI**: `tests/unit/test_krs_validators_and_state.py`, `tests/integration/test_krs_api_integration.py`, dan `scripts/explain_prerequisite.py`.
- **Revisi yang Dilakukan Mahasiswa**: Menjalankan `pytest` dan mencatat output aktual `EXPLAIN QUERY PLAN` ke dokumentasi.
- **Hasil Pengujian**: Lulus seluruh skenario unit, integrasi, dan 1.000 contoh Hypothesis.
- **Evaluasi Hasil Bantuan AI**: Hypothesis membantu memverifikasi bahwa invariant batas maksimal 24 SKS tidak pernah dilanggar pada kombinasi SKS acak 1–4.
