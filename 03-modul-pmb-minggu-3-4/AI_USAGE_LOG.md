# AI Usage Log – Project PMB Minggu 3 & 4

## 1. Informasi Model AI yang Digunakan
- **Model AI**: Gemini Pro
- **Tujuan Penggunaan**: Membantu perancangan dan implementasi modul PMB Minggu 3 (skema 3 tabel, migrasi Alembic, `POST /api/pmb/register`) serta kelanjutannya pada Minggu 4 (migration kolom `nim`, generator NIM `YYYYKKK-NNNN`, idempotency, penanganan race condition SQLite, `PUT /api/pmb/approve/{id}`, `GET /api/pmb/status/{id}`, `GET /api/pmb/stats`, dan unit test `pytest`).

## 2. Prompt yang Digunakan
1. **Minggu 3 – Skema, Migrasi & Registrasi**:
   > "Desain skema database PMB 3 tabel (`program_studi`, `jalur_masuk`, `calon_mahasiswa`) dengan SQLAlchemy 2.0, script migrasi Alembic, dan endpoint `POST /api/pmb/register` beserta pengujian pytest."
2. **Minggu 4 – Migration & NIM Generator**:
   > "Tambahkan kolom `nim` (unique, nullable, `YYYYKKK-NNNN`) melalui migration Alembic baru tanpa menghapus migration Minggu 3, lalu buat fungsi `generate_nim(tahun, kode_prodi, db)` yang menghasilkan nomor urut berurutan per tahun dan program studi."
3. **Minggu 4 – Idempotency & Race Condition**:
   > "Implementasikan `PUT /api/pmb/approve/{id}` yang idempotent (approve berulang tetap mengembalikan NIM lama) dan aman dari race condition di SQLite menggunakan `BEGIN IMMEDIATE`, `PRAGMA busy_timeout`, `UniqueConstraint`, dan mekanisme retry."
4. **Minggu 4 – Status, Stats & Pengujian**:
   > "Buat endpoint `GET /api/pmb/status/{id}` dan `GET /api/pmb/stats` berbasis query database, serta buat suite pytest untuk menguji seluruh skenario Minggu 4 termasuk `test_race_condition` multi-thread."

## 3. Fitur yang Dibantu AI
- **Migration Minggu 4**: `alembic/versions/20261119_0002_add_nim_to_calon_mahasiswa.py` dan pembaruan `app/models/calon_mahasiswa.py`.
- **Implementasi NIM Generator**: `app/services/nim_generator.py` dengan format `YYYYKKK-NNNN` dan validasi panjang kode prodi serta tahun.
- **Implementasi Idempotency**: Pengecekan status `approved` dan keberadaan `nim` sebelum memanggil `generate_nim` pada `app/services/pmb_service.py`.
- **Penanganan Race Condition**: Penambahan `PRAGMA busy_timeout=5000` di `app/database.py`, `BEGIN IMMEDIATE` sebelum pembacaan data pendaftar saat approve, `UniqueConstraint` pada kolom `nim`, dan retry saat `IntegrityError` / `OperationalError`.
- **Endpoint Minggu 4**: `PUT /api/pmb/approve/{id}`, `GET /api/pmb/status/{id}`, dan `GET /api/pmb/stats` pada `app/routes/pmb.py` serta schemas di `app/schemas/pmb.py`.
- **Pengujian & Debugging**: `tests/test_pmb_minggu4.py` mencakup 12 skenario utama termasuk `test_race_condition` dengan `ThreadPoolExecutor`.

## 4. Verifikasi dan Kontribusi Mahasiswa
- **Bagian yang Diperiksa dan Diverifikasi Mahasiswa**:
  - Memastikan fitur Minggu 3 (`POST /api/pmb/register` dan 22 test awal) tetap berjalan tanpa regresi.
  - Menjalankan `alembic upgrade head` dan menguji `alembic downgrade` di `.venv` lokal (Python 3.14.10).
  - Menjalankan `pytest --cov=app --cov-report=term-missing` di `.venv` lokal untuk memverifikasi seluruh test lulus dan coverage >= 80%.
  - Menguji keempat endpoint (`register`, `approve`, `status`, `stats`) melalui Swagger UI (`http://127.0.0.1:8000/docs`) dan Postman.
- **Kontribusi Mahasiswa**:
  - Memastikan pemisahan migration Minggu 3 dan Minggu 4 tetap terjaga, memahami alur transaksi `BEGIN IMMEDIATE` serta idempotency agar siap dijelaskan saat presentasi/evaluasi.
