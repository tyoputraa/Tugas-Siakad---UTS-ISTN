# Sistem Informasi Akademik (Sevima Mini) — Tugas PBO Minggu 1–12 & UTS

Repository lengkap mata kuliah **Pemrograman Berorientasi Objek (PBO)** yang menghimpun **Laporan Final UTS** (Perancangan UML Diagram, Modul PMB, dan Modul KRS) sekaligus seluruh rangkaian pengerjaan modul **Sistem Informasi Akademik (Sevima Mini)** dari **Minggu 1 hingga Minggu 12**.

---

## Identitas Mahasiswa & Tautan UTS

- **Nama Mahasiswa:** Zulkarnaen Putra Prasetyo
- **NIM:** 251636001
- **Kelas:** A
- **Mata Kuliah:** Pemrograman Berorientasi Objek (PBO)
- **Dosen Pengampu:** Akhmad Daniel Sembiring, ST., MT.
- **Laporan Final UML Diagram (PDF):** [`Laporan_Final_UML_UTS_PBO.pdf`](Laporan_Final_UML_UTS_PBO.pdf)
- **Link Repository GitHub:** [https://github.com/tyoputraa/Tugas-Siakad---UTS-ISTN](https://github.com/tyoputraa/Tugas-Siakad---UTS-ISTN)
- **Link Video YouTube Penjelasan UTS:** `[Tambahkan URL YouTube setelah video direkam dan diunggah]`
- **Naskah & Panduan Video YouTube:** [`09-uts-submission/video/MATERI_VIDEO_YOUTUBE_UTS_PBO.md`](09-uts-submission/video/MATERI_VIDEO_YOUTUBE_UTS_PBO.md)

---

## Ringkasan Pengumpulan UTS (Sesuai Ketentuan EdLink)

| Tahap UTS | Cakupan | Folder & Artefak Utama |
| :--- | :--- | :--- |
| **Tahap 1 — Modul PMB** | Skema 3 tabel, migrasi Alembic `0001`–`0002`, generator NIM `YYYYKKK-NNNN`, persetujuan *idempotent*, proteksi *race condition* SQLite (`BEGIN IMMEDIATE`), 4 endpoint `/api/pmb/*`, 34 tests. | [`03-modul-pmb-minggu-3-4/`](03-modul-pmb-minggu-3-4/) & [`09-uts-submission/diagrams/sequence-pmb.mmd`](09-uts-submission/diagrams/sequence-pmb.mmd) |
| **Tahap 2 — Modul KRS** | Integrasi 5 tabel KRS pada `calon_mahasiswa.nim`, *Chain of Responsibility* 4 validator (duplikasi, maks 24 SKS, bentrok jadwal, prasyarat minimal C via SQL `NOT EXISTS`), *State Machine* 4 status, 7 endpoint `/api/krs/*`, 47 tests + 1.000 contoh Hypothesis. | [`04-modul-krs-minggu-5-6/`](04-modul-krs-minggu-5-6/) & [`09-uts-submission/diagrams/sequence-krs.mmd`](09-uts-submission/diagrams/sequence-krs.mmd) |
| **Tahap 3 — Proses Perancangan UML** | Analisis domain 6 modul, evolusi 14 class ke 34 komponen *Modular Monolith* berbasis 5 prinsip **SOLID** & *Factory/Observer/Strategy*, pemecahan *God Object*, 0 *circular dependency* (DAG), 4 diagram sinkron 1-ke-1. | [`01-perancangan-uml-minggu-1/`](01-perancangan-uml-minggu-1/), [`02-refinement-uml-minggu-2/`](02-refinement-uml-minggu-2/), & [`Laporan_Final_UML_UTS_PBO.pdf`](Laporan_Final_UML_UTS_PBO.pdf) |

---

## Daftar Lengkap Tugas Minggu 1–12 & UTS

| No | Minggu | Folder Repository | Fokus Modul & Teknologi Utama |
| :-: | :-: | :--- | :--- |
| 01 | **Minggu 1** | [`01-perancangan-uml-minggu-1/`](01-perancangan-uml-minggu-1/) | Analisis domain 6 modul *Sevima Mini*, Class Diagram baseline (14 class), ADR-001 PDF, OPAR, AI Usage Log, bukti *before–after*. |
| 02 | **Minggu 2** | [`02-refinement-uml-minggu-2/`](02-refinement-uml-minggu-2/) | Refinement 4 diagram UML (Class 34 komponen SOLID, Use Case, Sequence PMB, Sequence KRS), `Final-UML-diagram.pdf`, ADR-002 PDF, audit sinkronisasi 1-ke-1, 7 PNG *before–after*. |
| 03 | **Minggu 3–4** | [`03-modul-pmb-minggu-3-4/`](03-modul-pmb-minggu-3-4/) | **Modul PMB:** FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, generator NIM `YYYYKKK-NNNN`, idempotency, race condition SQLite (`BEGIN IMMEDIATE`), 34 automated tests. |
| 04 | **Minggu 5–6** | [`04-modul-krs-minggu-5-6/`](04-modul-krs-minggu-5-6/) | **Modul KRS (Terintegrasi PMB):** 5 tabel relasional, *Chain of Responsibility* (4 validator), *State Machine* (`DRAFT`, `SUBMITTED`, `APPROVED`, `REVISION`), optimasi SQL `NOT EXISTS` + `EXPLAIN QUERY PLAN`, 47 tests + 1.000 contoh Hypothesis. |
| 05 | **Minggu 7–8** | [`05-modul-jadwal-minggu-7-8/`](05-modul-jadwal-minggu-7-8/) | **Modul Jadwal & Ruangan (`SiJadwal`):** Deteksi bentrok (Naive, Sweep Line, AVL Interval Tree), Observer Pattern + Swappable Channels, Transactional Outbox, `KRSInvalidator`, AI Rescheduling (`saring_saran`), ekspor `.ics` RFC 5545, Dashboard Admin. |
| 06 | **Minggu 9–10** | [`06-modul-nilai-transkrip-minggu-9-10/`](06-modul-nilai-transkrip-minggu-9-10/) | **Modul Nilai & Transkrip:** Grade Management, GPA Calculator (`calculate_ips`, `calculate_ipk`), ReportLab PDF Transcript Generator, SQLite Audit Trail Triggers & Views (`grade_history`), 8 halaman Web UI Bahasa Indonesia. |
| 07 | **Minggu 11** | [`07-modul-keuangan-spp-minggu-11/`](07-modul-keuangan-spp-minggu-11/) | **Modul Keuangan & Pembayaran SPP:** Billing Generator + APScheduler, Late Payment Penalty, Atomic Payment + Receipt, KRS Blocking (`HTTP 403`), Automatic Reminder, Webhook HMAC-SHA256 + idempotency, Dashboard & AI Financial Report. |
| 08 | **Minggu 12** | [`08-modul-presensi-qr-minggu-12/`](08-modul-presensi-qr-minggu-12/) | **Modul Presensi QR Code:** QR Code bertanda tangan JWT (`HS256`, 15 menit, anti-replay, rate limiter), validasi 9 tahap + geolokasi, Export Excel (`.xlsx`), AI Attendance Insights, Web UI Kamera QR. |
| 09 | **UTS** | [`09-uts-submission/`](09-uts-submission/) & [`Laporan_Final_UML_UTS_PBO.pdf`](Laporan_Final_UML_UTS_PBO.pdf) | Paket ringkas pengumpulan UTS: Laporan Final UML PDF (19 halaman + 4 lembar A3 vektor), 4 diagram `.mmd` final, 7 PNG *before–after*, dan naskah video presentasi YouTube. |

---

## Struktur Folder Utama

```text
Tugas-Siakad---UTS-ISTN/
├── README.md                                # Dokumentasi utama repository (Minggu 1–12 & UTS)
├── .gitignore                               # Pengecualian .venv, cache, DB lokal, log, & .env
├── Laporan_Final_UML_UTS_PBO.pdf            # Laporan Final UML Diagram UTS PBO (19 hal + 4 A3 Vektor)
│
├── 01-perancangan-uml-minggu-1/             # Analisis domain, Class Diagram awal, ADR-001
├── 02-refinement-uml-minggu-2/              # 4 Diagram UML Final SOLID, ADR-002, Final-UML-diagram.pdf
├── 03-modul-pmb-minggu-3-4/                 # Backend FastAPI Modul PMB (Minggu 3–4)
├── 04-modul-krs-minggu-5-6/                 # Backend FastAPI Modul PMB + KRS terintegrasi (Minggu 5–6)
├── 05-modul-jadwal-minggu-7-8/              # Full-stack Modul Jadwal, Observer, Outbox, & .ics (Minggu 7–8)
├── 06-modul-nilai-transkrip-minggu-9-10/    # Full-stack Modul Nilai, IPK, Trigger Audit, & PDF Transkrip (Minggu 9–10)
├── 07-modul-keuangan-spp-minggu-11/         # Full-stack Modul Keuangan SPP, Webhook, & KRS Blocking (Minggu 11)
├── 08-modul-presensi-qr-minggu-12/          # Full-stack Modul Presensi QR JWT, Excel, & AI Insights (Minggu 12)
└── 09-uts-submission/                       # Ringkasan diagram final & naskah video presentasi UTS
```

---

## Cara Menjalankan Salah Satu Modul Backend / Full-Stack

Setiap folder modul implementasi (`03` s.d. `08`) mandiri dengan `requirements.txt`, migrasi `alembic/`, dan suite `tests/` masing-masing (lihat `README.md` di dalam tiap folder untuk detail endpoint dan akun demo):

```powershell
# Contoh menjalankan Modul PMB + KRS (Minggu 5–6):
cd 04-modul-krs-minggu-5-6
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

Buka Swagger UI interaktif di `http://127.0.0.1:8000/docs`, dan jalankan pengujian otomatis dengan:

```powershell
$env:PYTHONPATH = "."
pytest -v
```
