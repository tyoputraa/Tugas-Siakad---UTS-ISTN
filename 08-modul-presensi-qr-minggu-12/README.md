# Sistem Presensi Mahasiswa Berbasis QR Code (PBO Minggu 12)

Aplikasi web full-stack **Sistem Presensi Mahasiswa Berbasis QR Code** yang dibangun menggunakan prinsip **Pemrograman Berorientasi Objek (PBO)**. Dosen dapat membuat QR Code bertanda tangan JWT (`HS256`) untuk sesi kuliah tertentu dengan masa berlaku 15 menit dan proteksi anti-replay, sementara mahasiswa dapat melakukan presensi dengan memindai QR Code (atau input token alternatif) disertai validasi jadwal kuliah, enrollment mata kuliah, pencegahan presensi ganda, geolokasi opsional, laporan kehadiran, export Microsoft Excel (`.xlsx`), serta **AI Attendance Insights** untuk deteksi pola dan early warning kehadiran.

---

## Teknologi yang Digunakan

- **Bahasa Pemrograman**: Python 3.14+
- **Backend Framework**: FastAPI + Uvicorn
- **ORM & Database**: SQLAlchemy 2.0 + SQLite (`presensi_qr.db`) + Alembic Migrations
- **QR Code & JWT Security**: `qrcode[pil]` (Pillow PNG) + `PyJWT` (`HS256`) + Sliding-Window Rate Limiter
- **Export Excel**: `openpyxl` (multi-sheet `.xlsx` dengan formatting rapi)
- **AI Analytics**: `AttendanceAnalyzer` (Statistical & Rule-Based Engine + dukungan opsional Gemini / OpenAI API via `httpx`)
- **Frontend UI**: Responsive HTML5 + CSS3 + Vanilla JavaScript + `html5-qrcode` (kamera QR opsional + fallback input token manual) + Browser Geolocation API (opsional)
- **Automated Testing**: `pytest` + FastAPI `TestClient`

---

## Struktur Folder

```text
modul-presensi-qr/
├── alembic/
│   ├── versions/
│   │   └── 20261127_0001_initial_schema.py   # Migrasi skema awal seluruh tabel
│   ├── env.py
│   └── script.py.mako
├── app/
│   ├── models/
│   │   ├── __init__.py
│   │   └── entities.py                       # Class PBO ORM: Student, Lecturer, Course, Schedule, Enrollment, AttendanceSession, Attendance, ScanAuditLog
│   ├── routers/
│   │   ├── __init__.py
│   │   └── attendance.py                     # Endpoint /attendance/qr/{schedule_id}, /attendance/scan, reports, export Excel, AI insights
│   ├── services/
│   │   ├── __init__.py
│   │   ├── qr_code_service.py                # QRCodeService + fungsi generate_attendance_qr(schedule_id, valid_minutes=15)
│   │   ├── attendance_service.py             # AttendanceService (validasi 9 tahap + anti-replay + duplicate check)
│   │   ├── report_service.py                 # AttendanceReportService (laporan per mahasiswa/MK + export Excel)
│   │   └── ai_analyzer_service.py            # AttendanceAnalyzer (pattern detection, early warning, AI/fallback)
│   ├── static/
│   │   ├── app.js                            # Controller UI SPA 8 halaman
│   │   └── styles.css                        # Styling responsif desktop & mobile
│   ├── templates/
│   │   └── index.html                        # Antarmuka web 8 halaman terintegrasi
│   ├── config.py                             # Konfigurasi environment variable (SECRET_KEY wajib dari env)
│   ├── database.py                           # Engine SQLAlchemy & session management
│   ├── exceptions.py                         # Hirarki domain exception PBO
│   ├── main.py                               # Factory & entry point FastAPI
│   ├── schemas.py                            # Validasi request/response Pydantic
│   ├── security.py                           # InputValidator, RateLimiter, GeolocationService
│   └── seed.py                               # Seeder data demo (dosen, mahasiswa, MK, jadwal, sesi, data hadir/terlambat/absen)
├── scripts/
│   └── init_db.py                            # Skrip migrasi Alembic + seed data demo
├── tests/
│   └── test_attendance_system.py             # Suite pengujian menyeluruh (11 skenario inti)
├── .env.example                              # Template konfigurasi environment
├── .gitignore
├── alembic.ini
├── pyproject.toml
├── requirements.txt
├── run.py                                    # Menjalankan server Uvicorn
└── README.md
```

---

## Cara Instalasi Dependency

Buka terminal (PowerShell) di dalam folder proyek `modul-presensi-qr`:

```powershell
# 1. Buat virtual environment (jika belum ada)
python -m venv .venv

# 2. Aktifkan virtual environment
.\.venv\Scripts\Activate.ps1

# 3. Instal seluruh dependency
pip install -r requirements.txt
```

---

## Cara Konfigurasi Environment

1. Salin file `.env.example` menjadi `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Pastikan `SECRET_KEY` diisi dengan kunci acak yang kuat (minimal 16 karakter; disarankan 64 karakter hex):
   ```powershell
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
3. Variabel penting di `.env`:
   - `SECRET_KEY` (**wajib**): Kunci rahasia JWT `HS256` (tidak pernah ditulis hardcoded di source code).
   - `DATABASE_URL`: Default `sqlite:///./presensi_qr.db`.
   - `QR_DEFAULT_VALID_MINUTES`: Masa berlaku default QR Code (`15` menit).
   - `ATTENDANCE_PRESENT_WINDOW_MINUTES`: Batas status `hadir` (`15` menit).
   - `ATTENDANCE_LATE_WINDOW_MINUTES`: Batas maksimal status `terlambat` (`30` menit).
   - `RATE_LIMIT_MAX_REQUESTS` & `RATE_LIMIT_WINDOW_SECONDS`: Rate limiting endpoint scan (default 15 request / 60 detik).
   - `GEMINI_API_KEY` / `OPENAI_API_KEY` (*opsional*): Jika diisi, AI Insights memanfaatkan LLM berbasis statistik aktual; jika kosong, otomatis menggunakan statistical & rule-based analyzer.

---

## Cara Menjalankan Database & Migrasi

Jalankan migrasi Alembic dan pengisian data demo melalui satu perintah:

```powershell
.\.venv\Scripts\python.exe scripts\init_db.py
```

Atau jalankan migrasi Alembic secara terpisah:

```powershell
.\.venv\Scripts\alembic.exe upgrade head
```

---

## Cara Menjalankan Aplikasi

```powershell
.\.venv\Scripts\python.exe run.py
```

Setelah server berjalan, buka browser di:
- **Aplikasi Web UI**: `http://127.0.0.1:8000`
- **Dokumentasi Interaktif API (Swagger)**: `http://127.0.0.1:8000/docs`
- **Health Check**: `http://127.0.0.1:8000/health`

---

## Data Demo untuk Pengujian

Aplikasi menyediakan data demo siap uji secara otomatis:

- **4 Dosen**:
  - Dr. Andi Wijaya, M.Kom. (`IF301` Pemrograman Berorientasi Objek, `IF305` Keamanan Jaringan)
  - Prof. Siti Rahmawati, Ph.D. (`IF302` Basis Data Lanjut)
  - Budi Hartono, S.T., M.T. (`IF303` Rekayasa Perangkat Lunak)
  - Dr. Dewi Lestari, M.Sc. (`IF304` Kecerdasan Buatan)
- **5 Jadwal Kuliah**:
  - `IF301` (Kelas A, Lab PBO 301) & `IF302` (Kelas A, Ruang R.204): **Otomatis dijadwalkan pada HARI INI** agar bisa langsung diuji Generate QR & Scan kapan pun.
  - `IF303` (Kelas Pagi, **Senin 07:00**, Lab RPL 201): Tingkat absensi ~41.7% untuk memicu pola absensi Senin & jam 07:00 di AI Insights.
  - `IF304` & `IF305`: Dijadwalkan pada hari lain (bukan hari ini) untuk menguji validasi penolakan jadwal non-hari-ini.
- **12 Mahasiswa (`2024001` – `2024012`) & Enrollment**:
  - Terdaftar di `IF301` (PBO): `2024001` s.d. `2024008` *(uji tidak terdaftar: `2024009` – `2024012`)*.
  - Terdaftar di `IF302` (Basis Data): `2024005` s.d. `2024012` *(uji tidak terdaftar: `2024001` – `2024004`)*.
  - Mahasiswa berisiko `< 75%` pada data historis: antara lain `2024003` (Citra Dewi), `2024006` (Fajar Nugroho), `2024007` (Galih Permana), `2024009` (Irfan Hakim), `2024011` (Kevin Mahendra).

---

## Panduan Menguji Fitur Utama

### 1. Menguji Generate QR Code
- **Via UI**: Buka menu **Generate QR Code**, pilih jadwal bertanda `[HARI INI]` (mis. `IF301 - Pemrograman Berorientasi Objek`), lalu klik **Generate QR Code Baru**. QR Code muncul lengkap dengan countdown 15 menit, `session_identifier`, dan token JWT yang dapat disalin.
- **Via Endpoint Langsung**:
  ```powershell
  curl.exe -i "http://127.0.0.1:8000/attendance/qr/1" --output qr_sesi.png
  ```
  Endpoint mengembalikan gambar PNG (`image/png`) beserta header `X-Attendance-Token`, `X-Session-Id`, `X-Generated-At`, dan `X-Expires-At`.

### 2. Menguji Presensi Mahasiswa (`POST /attendance/scan`)
- **Via UI**: Dari halaman Generate QR klik **Uji Scan Token Ini →**, atau buka menu **Scan QR Mahasiswa**.
  - **Uji Hadir**: Pilih mahasiswa terdaftar (mis. `2024001` untuk `IF301`), klik **Kirim Presensi Sekarang** → status **HADIR**.
  - **Uji Presensi Ganda**: Klik kirim ulang dengan NIM dan token sama → status **DITOLAK** (`DUPLICATE_ATTENDANCE`).
  - **Uji Mahasiswa Tidak Terdaftar**: Ubah NIM ke `2024009` pada token `IF301` → status **DITOLAK** (`STUDENT_NOT_ENROLLED`).
  - **Uji Geolokasi Opsional**: Centang *Sertakan Validasi Lokasi GPS*, pilih **Preset: Luar Radius (Ditolak)** → ditolak dengan jarak terhitung (`GEOLOCATION_OUT_OF_RANGE`); pilih **Preset: Dalam Kampus (Valid)** → diterima (`verified`).
  - **Uji Anti-Replay**: Klik **Rotasi Token Sesi Ini** di halaman Generate QR lalu coba kirim token lama → status **DITOLAK** (`REPLAY_OR_REVOKED_TOKEN`).
- **Via cURL / PowerShell**:
  ```powershell
  curl.exe -X POST "http://127.0.0.1:8000/attendance/scan" `
    -H "Content-Type: application/json" `
    -d "{\"token\":\"<JWT_TOKEN>\",\"nim\":\"2024001\"}"
  ```

### 3. Menguji Laporan Presensi & Export Excel
- **Via UI**:
  - Buka **Laporan Presensi** untuk melihat tab **Laporan per Mata Kuliah** (lengkap dengan panel merah **Warning < 75%**) dan tab **Laporan per Mahasiswa**.
  - Buka **Export Excel**, pilih mata kuliah (atau *Semua Mata Kuliah*), tinjau pratinjau tabel, lalu klik **Unduh File Excel (.xlsx)**.
- **Via Endpoint**:
  ```powershell
  curl.exe "http://127.0.0.1:8000/api/reports/export/excel" --output laporan_presensi.xlsx
  ```

### 4. Menguji AI Attendance Insights
- **Via UI**: Buka menu **AI Attendance Insights** untuk melihat analisis otomatis dari data aktual database (Early Warnings, Mahasiswa Berisiko `<75%`, Pola Hari Senin & Jam `07:00`, dan Rekomendasi Tindakan). Anda juga bisa mengklik **Muat Data Aktual ke JSON** atau **Uji Data Tidak Cukup** lalu klik **Analisis JSON Ini** untuk menguji langsung `POST /api/insights/analyze`.
- **Via Endpoint**:
  ```powershell
  curl.exe "http://127.0.0.1:8000/api/insights"
  ```

### 5. Menjalankan Automated Testing (`pytest`)
```powershell
.\.venv\Scripts\pytest.exe
```
