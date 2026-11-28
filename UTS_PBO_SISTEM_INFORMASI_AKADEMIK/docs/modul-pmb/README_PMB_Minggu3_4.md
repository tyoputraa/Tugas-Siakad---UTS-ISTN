# Sistem Penerimaan Mahasiswa Baru (PMB) – Minggu 3 & 4

Backend REST API untuk sistem Penerimaan Mahasiswa Baru (PMB) menggunakan **FastAPI**, **SQLAlchemy 2.0**, **Alembic**, **Pydantic v2**, dan **SQLite**.

## Fitur Utama

### Minggu 3
- **3 Tabel Database & Constraint**: `program_studi`, `jalur_masuk`, dan `calon_mahasiswa` dengan Primary Key, Foreign Key, Unique Constraint (`email`, `kode`), Not Null, dan CheckConstraint (`status`, format telepon Indonesia).
- **Migrasi Alembic**: Script migrasi awal (`20261119_0001_initial_pmb_tables.py`) dengan `upgrade` dan `downgrade`.
- **Endpoint Registrasi**: `POST /api/pmb/register` (status awal `pending`, HTTP 201 sukses, HTTP 409 email duplikat, HTTP 400 validasi/FK tidak valid).

### Minggu 4
- **Persetujuan & Generator NIM Otomatis**: `PUT /api/pmb/approve/{id}` mengubah status menjadi `approved`, mengisi `approved_at`, dan menghasilkan NIM unik format `YYYYKKK-NNNN`.
- **Idempotency**: Pemanggilan `PUT /api/pmb/approve/{id}` berulang pada pendaftar yang sudah `approved` tidak menghasilkan NIM baru dan selalu mengembalikan NIM yang sama.
- **Keamanan Race Condition**: Menggunakan `PRAGMA busy_timeout=5000`, transaksi `BEGIN IMMEDIATE` pada SQLite, `UniqueConstraint` pada kolom `nim`, serta retry otomatis saat terjadi konflik transaksi.
- **Cek Status Pendaftar**: `GET /api/pmb/status/{id}` menampilkan detail pendaftar, prodi, jalur masuk, status, dan NIM.
- **Dashboard Statistik**: `GET /api/pmb/stats` menghitung total pendaftar, jumlah per status, per program studi, dan per jalur masuk langsung dari database.

## Format NIM dan Cara Kerjanya

Format NIM: **`YYYYKKK-NNNN`**
- `YYYY`: Tahun penerimaan (4 digit, contoh `2025`).
- `KKK`: Kode program studi (3 karakter, contoh `001` untuk Teknik Informatika).
- `NNNN`: Nomor urut 4 digit yang bertambah berurutan per tahun dan program studi (contoh `0001`, `0002`, ...).

Contoh: `2025001-0001`, `2025001-0002`, `2025002-0001`.

## Instalasi & Virtual Environment

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Cara Menjalankan Migration (Alembic)

1. Jalankan seluruh migrasi hingga revisi terbaru (Minggu 3 + Minggu 4) pada database utama (`pmb.db`):

```powershell
alembic upgrade head
```

2. Menguji `upgrade` dan `downgrade` pada database sementara tanpa merusak `pmb.db`:

```powershell
$env:DATABASE_URL="sqlite:///./test_migration.db"
alembic upgrade head
alembic downgrade 20261119_0001
alembic downgrade base
Remove-Item Env:DATABASE_URL
Remove-Item .\test_migration.db
```

## Cara Menjalankan Aplikasi

```powershell
uvicorn app.main:app --reload
```

Swagger UI tersedia di: **http://127.0.0.1:8000/docs**

## Cara Menjalankan Testing & Melihat Coverage

```powershell
pytest --cov=app --cov-report=term-missing
```

## Daftar Endpoint & Contoh JSON

### 1. `POST /api/pmb/register`
```json
{
  "nama_lengkap": "Budi Santoso",
  "email": "budi.santoso@example.com",
  "phone": "081234567890",
  "tanggal_lahir": "2006-05-14",
  "alamat": "Jl. Merdeka No. 10, Jakarta",
  "program_studi_id": 1,
  "jalur_masuk_id": 1
}
```

### 2. `PUT /api/pmb/approve/{id}`
Request body opsional (jika dikosongkan, `tahun` otomatis menggunakan tahun berjalan):
```json
{
  "tahun": 2025
}
```
Contoh Response `200 OK`:
```json
{
  "id": 1,
  "nama_lengkap": "Budi Santoso",
  "email": "budi.santoso@example.com",
  "status": "approved",
  "nim": "2025001-0001",
  "approved_at": "2026-11-19T06:40:00Z",
  "program_studi": {
    "id": 1,
    "kode": "001",
    "nama": "Teknik Informatika",
    "fakultas": "Fakultas Ilmu Komputer"
  },
  "jalur_masuk": {
    "id": 1,
    "kode": "SNBP",
    "nama": "Seleksi Nasional Berdasarkan Prestasi"
  }
}
```

### 3. `GET /api/pmb/status/{id}`
Mengembalikan data pendaftar lengkap beserta `status` dan `nim` (`null` jika masih `pending`). Mengembalikan `404 Not Found` jika ID tidak ada.

### 4. `GET /api/pmb/stats`
Mengembalikan ringkasan `total_pendaftar`, `pending`, `approved`, `rejected`, `per_program_studi`, dan `per_jalur_masuk`.
