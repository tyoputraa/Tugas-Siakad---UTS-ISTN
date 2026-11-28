# Sistem Manajemen Pembayaran SPP Mahasiswa (PBO Minggu 11: Modul Keuangan)

Aplikasi web full-stack **Sistem Manajemen Pembayaran SPP Mahasiswa** yang dibangun dengan prinsip **Pemrograman Berorientasi Objek (PBO)** menggunakan Python (FastAPI, SQLAlchemy, Alembic, APScheduler) dan antarmuka web responsif modern.

## Fitur Utama

1. **Payment Schema & Relasi Database**
   - Tabel inti: `billing`, `payment`, `payment_method`, ditambah `students`, `users`, `semester_configs`, `reminder_log`, `receipt_log`, `webhook_log`, `system_settings`, dan `krs_submissions`.
   - Status billing otomatis: `unpaid`, `partial`, `paid`, `overdue`.
   - Migrasi database dengan **Alembic** (`alembic/versions/0001_initial_schema.py`) dan enforcement Foreign Key SQLite.

2. **Billing Service & Semester Billing Generator (OOP)**
   - `BillingService.generate_billing(semester)`: membuat tagihan otomatis bagi seluruh mahasiswa aktif (`Teknik`: Rp5.000.000, `Ekonomi`: Rp4.000.000), jatuh tempo 14 hari (2 minggu) setelah semester dimulai, status awal `unpaid`, dan anti-duplikat `(nim, semester)`.
   - **APScheduler** cron job otomatis berjalan setiap awal semester (`1 Februari & 1 September`), evaluasi denda harian, dan pengiriman reminder harian.
   - **Late Payment Penalty**: deteksi otomatis tagihan melewati `due_date`, pembaruan status `overdue`, serta kebijakan denda keterlambatan yang dapat dikonfigurasi (via `.env` maupun UI).
     > **Asumsi Default Denda:** `2%` dari tagihan pokok per periode 30 hari keterlambatan dengan plafon maksimal `10%` (juga mendukung mode nominal tetap `fixed_per_month` misal Rp100.000/30 hari).

3. **Payment Processing Atomic & Receipt**
   - `PaymentService.process_payment(billing_id, amount, method)` berjalan di dalam database transaction atomic (`begin_nested` + rollback otomatis jika gagal).
   - Otomatis membuat nomor bukti pembayaran (`RCP-...`), menyimpan log di `receipt_log`, mengirim via SMTP (atau simulasi email jika SMTP belum diatur), dan dapat dicetak langsung di aplikasi.

4. **KRS Blocking (`KRSService`)**
   - `KRSService.check_krs_eligibility(nim)` dan endpoint `GET /api/krs/eligibility/{nim}` yang dapat dipanggil langsung oleh modul akademik.
   - Simulasi pengisian KRS (`POST /api/krs/submit`): mahasiswa dengan tunggakan SPP otomatis diblokir (`HTTP 403`), sedangkan mahasiswa lunas dapat mengisi KRS (`HTTP 200`).

5. **Automatic Payment Reminder (`ReminderService`)**
   - 3 kategori reminder otomatis: `before_due` (H-3 jatuh tempo), `overdue` (1–60 hari), dan `overdue_2_months` (>60 hari).
   - Anti-duplikasi berdasarkan `(billing_id, reminder_type)` tersimpan di `reminder_log` dan tampil di Dashboard Mahasiswa & Admin.

6. **Payment Gateway Webhook Simulation (`PaymentWebhookService`)**
   - Endpoint `POST /payment/webhook` dengan verifikasi **HMAC-SHA256 signature** dan mekanisme **idempotency** berbasis `transaction_id` agar pengiriman ulang tidak menimbulkan pencatatan ganda.
   - Tersedia halaman simulator interaktif + generator perintah `curl` siap pakai.

7. **Dashboard Keuangan Real-Time**
   - KPI global, grafik pembayaran SPP per bulan (dengan perbandingan pertumbuhan MoM%), rekapitulasi per program studi (Collection Rate = `Total Pembayaran / Total Tagihan x 100%`), rekapitulasi per mahasiswa, serta Portal Dashboard Mahasiswa.

8. **AI Financial Report (`FinancialReportService`)**
   - Menganalisis data aktual database maupun upload/paste CSV (`nim,jumlah,tanggal,status`).
   - Menghasilkan JSON terstruktur berisi: total revenue bulan ini, collection rate, top 10 mahasiswa dengan tunggakan terbesar, jumlah & daftar mahasiswa menunggak >2 bulan, insights faktual, dan rekomendasi aksi.
   - Mendukung integrasi opsional **Gemini API** (jika `GEMINI_API_KEY` diisi di `.env`) dengan fallback **Statistical Rule-Based Analyzer** yang 100% deterministik dan akurat tanpa halusinasi.

---

## Teknologi yang Digunakan

- **Backend**: Python 3.14, FastAPI, Uvicorn, Pydantic v2
- **Database & Migration**: SQLAlchemy 2.x, SQLite (dukungan PostgreSQL/MySQL via `DATABASE_URL`), Alembic
- **Scheduler**: APScheduler (`BackgroundScheduler` + `CronTrigger`)
- **Frontend**: Jinja2 Templates, HTML5, CSS3 Modern Responsive, Vanilla JavaScript, Grafik SVG Interaktif
- **Testing**: Pytest, FastAPI TestClient, `curl.exe`

---

## Struktur Folder

```text
modul-keuangan-spp/
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       └── 0001_initial_schema.py
├── app/
│   ├── models/
│   │   ├── __init__.py
│   │   └── entities.py          # Student, Billing, Payment, PaymentMethod, dll.
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── api.py               # REST API & POST /payment/webhook
│   │   └── auth.py              # Login / Logout / Session
│   ├── services/
│   │   ├── auth_service.py
│   │   ├── billing_service.py
│   │   ├── dashboard_service.py
│   │   ├── financial_report_service.py
│   │   ├── krs_service.py
│   │   ├── payment_service.py
│   │   ├── receipt_service.py
│   │   ├── reminder_service.py
│   │   ├── scheduler_service.py
│   │   └── webhook_service.py
│   ├── static/
│   │   ├── core.js
│   │   ├── pages.js
│   │   └── styles.css
│   ├── templates/
│   │   ├── app.html
│   │   └── login.html
│   ├── config.py
│   ├── database.py
│   ├── dependencies.py
│   ├── exceptions.py
│   ├── main.py
│   ├── schemas.py
│   ├── security.py
│   └── seed.py
├── scripts/
│   └── init_db.py
├── tests/
│   └── test_spp_system.py
├── .env.example
├── alembic.ini
├── requirements.txt
├── run.py
└── README.md
```

---

## Instalasi & Konfigurasi

### 1. Buat Virtual Environment & Install Dependency

```powershell
cd C:\Users\tyopu\Downloads\modul-keuangan-spp
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Konfigurasi Environment

Salin `.env.example` menjadi `.env` (file `.env` bawaan sudah tersedia dan siap pakai):

```powershell
copy .env.example .env
```

Variabel penting di `.env`:
- `WEBHOOK_SECRET`: secret key untuk verifikasi HMAC-SHA256 webhook (default: `spp-webhook-secret-key-2026`).
- `TUITION_TEKNIK` / `TUITION_EKONOMI`: nominal SPP default (`5000000` / `4000000`).
- `PENALTY_MODE`, `PENALTY_RATE_PERCENT`, `PENALTY_MAX_PERCENT`: konfigurasi denda keterlambatan.
- `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` *(opsional)*: jika kosong, email reminder & receipt otomatis berjalan dalam mode simulasi + tersimpan di log.
- `GEMINI_API_KEY` *(opsional)*: jika diisi, narasi AI Financial Report akan diperkaya menggunakan Gemini API.

### 3. Menjalankan Migrasi Database & Data Demo

```powershell
# Jalankan migrasi Alembic
.\.venv\Scripts\alembic.exe upgrade head

# Isi data demo (atau reset data demo dengan --reset)
.\.venv\Scripts\python.exe scripts\init_db.py
```

---

## Cara Menjalankan Aplikasi

```powershell
.\.venv\Scripts\python.exe run.py
```

Buka browser dan akses:
- **Aplikasi Web**: `http://127.0.0.1:8000`
- **Dokumentasi Swagger API**: `http://127.0.0.1:8000/docs`

### Akun Demo

| Role | Username / NIM | Password | Keterangan |
| :--- | :--- | :--- | :--- |
| **Admin Keuangan** | `admin` | `admin123` | Akses penuh dashboard, generate billing, payment, webhook, reminder, AI report |
| **Mahasiswa (Lunas)** | `2301001` | `mhs123` | Budi Santoso (Teknik) — Seluruh SPP lunas, **Eligible KRS** |
| **Mahasiswa (Overdue)** | `2301002` | `mhs123` | Andi Pratama (Teknik) — Tunggakan >2 bulan + denda, **KRS Terblokir** |
| **Mahasiswa (Partial)** | `2301003` | `mhs123` | Citra Dewi Lestari (Teknik) — Pembayaran cicilan sebagian |
| **Mahasiswa (Ekonomi Lunas)** | `2302001` | `mhs123` | Sari Rahmawati (Ekonomi) — Lunas, **Eligible KRS** |

*(Seluruh mahasiswa demo lainnya juga dapat login dengan `<NIM>` dan password `mhs123`.)*

---

## Cara Menguji Pembayaran & Webhook dengan `curl`

### 1. Melalui Antarmuka Web
- **Pembayaran Manual**: Login sebagai `admin` → **Daftar Tagihan** → klik **Detail** pada tagihan belum lunas → isi nominal di form **Catat Pembayaran Manual** → bukti pembayaran (`Receipt`) otomatis muncul.
- **Pembayaran Simulasi Gateway**: Masuk ke menu **Simulasi Gateway & Webhook** → pilih tagihan → klik **Proses Pembayaran Simulasi** → klik **Uji Idempotency** untuk memastikan transaksi duplikat tidak tercatat dua kali.

### 2. Menguji Webhook Langsung via `curl`

Signature dihitung menggunakan `HMAC-SHA256` dengan kunci `WEBHOOK_SECRET` terhadap canonical string:
`<transaction_id>|<billing_id>|<amount>|<status>`

Anda dapat menyalin perintah `curl` siap pakai langsung dari halaman **Simulasi Gateway & Webhook**, atau buat signature melalui Python:

```powershell
.\.venv\Scripts\python.exe -c "from app.security import compute_webhook_signature; print(compute_webhook_signature('TRX-CURL-001', 19, 5000000, 'success'))"
```

Lalu kirim request ke `POST /payment/webhook`:

```powershell
curl.exe -X POST http://127.0.0.1:8000/payment/webhook ^
  -H "Content-Type: application/json" ^
  -d "{\"transaction_id\":\"TRX-CURL-001\",\"billing_id\":19,\"amount\":5000000,\"status\":\"success\",\"signature\":\"<HASIL_SIGNATURE_HMAC>\"}"
```

Jika perintah yang sama dijalankan dua kali, respons kedua tetap mengembalikan `HTTP 200 OK` dengan `"idempotent": true` dan pembayaran tidak dicatat ulang.

### 3. Menguji Cek Kelayakan KRS via `curl`

```powershell
# Mahasiswa lunas (eligible: true)
curl.exe http://127.0.0.1:8000/api/krs/eligibility/2301001

# Mahasiswa menunggak (eligible: false)
curl.exe http://127.0.0.1:8000/api/krs/eligibility/2301002
```

---

## Menjalankan Automated Test Suite

```powershell
.\.venv\Scripts\pytest.exe -v
```
