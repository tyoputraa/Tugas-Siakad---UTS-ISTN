# UTS Pemrograman Berorientasi Objek (PBO) — Sistem Informasi Akademik (Sevima Mini)

Repository pengumpulan **Ujian Tengah Semester (UTS)** mata kuliah **Pemrograman Berorientasi Objek (PBO)** yang merangkum hasil perancangan **UML Diagram** serta implementasi backend **Sistem Informasi Akademik (Sevima Mini)** pada tiga tahap sesuai ketentuan EdLink:

1. **Tahap 1 — Modul PMB** (*Penerimaan Mahasiswa Baru*, implementasi Minggu 3–4).
2. **Tahap 2 — Modul KRS** (*Kartu Rencana Studi*, implementasi Minggu 5–6).
3. **Tahap 3 — Proses Perancangan UML Diagram Sistem Informasi Akademik** (analisis domain, iterasi, audit, dan refinement SOLID Minggu 1–2).

---

## Identitas Pengumpulan

> *Catatan: Tautan YouTube di bawah sengaja dibiarkan sebagai placeholder hingga rekaman video selesai diunggah manual.*

- **Nama Mahasiswa:** Zulkarnaen Putra Prasetyo
- **NIM:** 251636001
- **Kelas:** A
- **Mata Kuliah:** Pemrograman Berorientasi Objek (PBO)
- **Dosen Pengampu:** Akhmad Daniel Sembiring, ST., MT.
- **File Laporan Final UML (PDF):** [`Laporan_Final_UML_UTS_PBO.pdf`](Laporan_Final_UML_UTS_PBO.pdf)
- **Link Repository GitHub:** [https://github.com/tyoputraa/Tugas-Siakad---UTS-ISTN](https://github.com/tyoputraa/Tugas-Siakad---UTS-ISTN)
- **Link Video YouTube Penjelasan Pengerjaan:** `[Tambahkan URL YouTube setelah video direkam dan diunggah]`

---

## 1. Deskripsi Sistem Informasi Akademik (Sevima Mini)

**Sevima Mini** adalah proyek Sistem Informasi Akademik skala perguruan tinggi kecil yang dirancang secara berorientasi objek (OOP & SOLID) sejak Minggu 1–2 dengan arsitektur **Modular Monolith**, kemudian diimplementasikan secara bertahap. Cakupan perancangan menyeluruh mencakup enam modul domain (PMB, KRS, Jadwal & Ruangan, Nilai & Transkrip, Keuangan/SPP, dan Presensi QR Code), sedangkan **ruang lingkup UTS** berfokus pada:

- **Perancangan & Finalisasi 4 Diagram UML** (*Class Diagram*, *Use Case Diagram*, *Sequence Diagram PMB*, dan *Sequence Diagram Validasi KRS*) yang saling sinkron 1-ke-1.
- **Implementasi Backend REST API Modul PMB dan Modul KRS** yang terintegrasi dalam satu basis kode menggunakan **Python**, **FastAPI**, **SQLAlchemy 2.0**, **Alembic**, **Pydantic v2**, **SQLite**, serta pengujian otomatis menggunakan **Pytest** dan **Hypothesis**.

---

## 2. Tahap 1 — Modul PMB (Penerimaan Mahasiswa Baru)

Implementasi modul PMB (hasil pengerjaan Minggu 3–4, terintegrasi penuh di folder `src/`) menyediakan layanan pendaftaran hingga persetujuan calon mahasiswa baru:

- **Skema Database Relasional (3 Tabel + Migrasi Alembic `0001` & `0002`):**
  - `program_studi` (`id`, `kode` 3 karakter unik, `nama`, `fakultas`) — *seed*: Teknik Informatika (`001`), Sistem Informasi (`002`), Teknik Elektro (`003`).
  - `jalur_masuk` (`id`, `kode` unik, `nama`, `deskripsi`) — *seed*: `SNBP`, `SNBT`, `MANDIRI`.
  - `calon_mahasiswa` (`id`, `nama_lengkap`, `email` unik, `phone` ber-`CheckConstraint` format Indonesia, `tanggal_lahir`, `alamat`, FK `program_studi_id`, FK `jalur_masuk_id`, `status` [`pending`/`approved`/`rejected`], `nim` unik nullable `YYYYKKK-NNNN`, `created_at`, `approved_at`).
- **Pembangkitan NIM Otomatis (`src/app/services/nim_generator.py`):** Format **`YYYYKKK-NNNN`** (4 digit tahun + 3 karakter kode prodi + 4 digit nomor urut berurutan per tahun & prodi, contoh: `2025001-0001`).
- **Idempotency & Proteksi Race Condition (`src/app/services/pmb_service.py`):**
  - Pemanggilan ulang `PUT /api/pmb/approve/{id}` pada pendaftar yang sudah `approved` tetap mengembalikan NIM lama tanpa membuat nomor baru.
  - Menggunakan `PRAGMA foreign_keys=ON`, `PRAGMA busy_timeout=5000`, transaksi `BEGIN IMMEDIATE`, `UniqueConstraint` pada `nim`, serta mekanisme retry otomatis.
- **Endpoint REST API Modul PMB (`src/app/routes/pmb.py`):**
  - `POST /api/pmb/register` — Pendaftaran calon mahasiswa baru (`201 Created`, `409 Conflict` untuk email duplikat, `400 Bad Request` untuk input/FK tidak valid).
  - `PUT /api/pmb/approve/{id}` — Persetujuan pendaftaran dan penerbitan NIM otomatis secara idempotent.
  - `GET /api/pmb/status/{id}` — Cek detail pendaftar, prodi, jalur masuk, status, dan NIM.
  - `GET /api/pmb/stats` — Statistik pendaftar total, per status, per program studi, dan per jalur masuk.
- **Diagram UML Terkait:** [`diagrams/sequence-pmb.mmd`](diagrams/sequence-pmb.mmd) & [`diagrams/images/sequence-pmb-after.png`](diagrams/images/sequence-pmb-after.png).

---

## 3. Tahap 2 — Modul KRS (Kartu Rencana Studi)

Implementasi modul KRS (hasil pengerjaan Minggu 5–6, terintegrasi di atas modul PMB melalui relasi `krs.nim -> calon_mahasiswa.nim`) mencakup:

- **Skema Database Relasional (5 Tabel Baru + Migrasi Alembic `0003`):**
  - `skala_nilai` (`huruf` A–E, `bobot` 4.00–0.00, `keterangan`).
  - `matakuliah` (`kode_mk`, `nama_mk`, `sks` 1–6, `semester_paket`, `hari`, `jam_mulai`, `jam_selesai`, `kuota`).
  - `prerequisite` (`kode_mk`, `prasyarat_kode_mk`, `min_nilai` default `C`, ber-index & mencegah self-prerequisite).
  - `krs` (`id`, FK `nim -> calon_mahasiswa.nim`, `semester`, `tahun_akademik`, `status`, `dosen_pa_id`, `catatan_revisi`, unique per `nim + semester + tahun_akademik`).
  - `krs_detail` (`id`, FK `krs_id`, FK `kode_mk`, FK `nilai_huruf`, unique per `krs_id + kode_mk`).
- **Validasi Berbasis *Chain of Responsibility* (`src/app/validators/krs_validators.py`):**
  - Rantai 4 validator modular dengan eksekusi *fail-fast*:
    1. `DuplicateValidator` — Mencegah pengambilan mata kuliah ganda dalam satu semester.
    2. `SKSValidator` — Menjaga batas maksimal **24 SKS** per semester.
    3. `ConflictValidator` — Mendeteksi irisan interval jam perkuliahan pada hari yang sama.
    4. `PrerequisiteValidator` — Memeriksa kelulusan prasyarat minimal nilai **C** pada semester sebelumnya menggunakan query SQL **`NOT EXISTS`** teroptimasi indeks (terverifikasi 100% `SEARCH ... USING INDEX` via `scripts/explain_prerequisite.py`).
- **Manajemen Status Berbasis *State Machine* (`src/app/services/krs_state.py`):**
  - Transisi sah: `DRAFT -> SUBMITTED`, `SUBMITTED -> APPROVED`, `SUBMITTED -> REVISION`, dan `REVISION -> SUBMITTED`.
  - Transisi ilegal (misalnya `DRAFT -> APPROVED` atau mengubah `APPROVED`) ditolak melalui `InvalidStateTransitionError` (`HTTP 400`).
- **Orkestrator Transaksi Atomik (`KRSManager` — `src/app/services/krs_service.py`) & 7 Endpoint (`src/app/routes/krs.py`):**
  - `POST /api/krs/{nim}/courses` — Tambah mata kuliah dengan validasi penuh & transaksi `BEGIN IMMEDIATE`.
  - `DELETE /api/krs/{nim}/courses/{kode_mk}` — Hapus mata kuliah (hanya saat `DRAFT` atau `REVISION`).
  - `GET /api/krs/{nim}` — Lihat detail KRS, daftar mata kuliah, dan total SKS.
  - `POST /api/krs/{nim}/validate` — Validasi seluruh aturan KRS sebelum submit.
  - `POST /api/krs/{nim}/submit` — Ajukan KRS (`DRAFT`/`REVISION` → `SUBMITTED`).
  - `POST /api/krs/{nim}/approve` — Persetujuan KRS oleh Dosen PA (`SUBMITTED` → `APPROVED`).
  - `POST /api/krs/{nim}/revision` — Pengembalian KRS untuk revisi oleh Dosen PA (`SUBMITTED` → `REVISION`).
- **Pengujian Otomatis:** Total **47 test lulus** (34 test PMB termasuk 6-thread race condition + 13 test KRS mencakup unit test, integration test, `EXPLAIN QUERY PLAN`, serta **property-based testing 1.000 contoh acak dengan Hypothesis**).
- **Diagram UML Terkait:** [`diagrams/sequence-krs.mmd`](diagrams/sequence-krs.mmd) & [`diagrams/images/sequence-krs-after.png`](diagrams/images/sequence-krs-after.png).

---

## 4. Tahap 3 — Proses Perancangan UML Diagram Sistem Informasi Akademik

Proses perancangan UML dilakukan secara bertahap dan terdokumentasi penuh dari Minggu 1 hingga Minggu 2:

1. **Fondasi Minggu 1 (`docs/perancangan-uml/analisis-domain.md`, `ADR-001`):**
   - Analisis kata benda & kata kerja pada 6 modul Sevima Mini menghasilkan **14 class awal** (hierarki `User` abstrak + 4 turunan, 5 class inti `Course`, `Enrollment`, `Schedule`, `Grade`, `Payment`, serta `ProgramStudi`, `Attendance`, `KRSValidator`, `TranscriptService`) yang bebas *circular dependency*.
2. **Audit & Identifikasi Kesenjangan (`docs/perancangan-uml/review-minggu-1.md`):**
   - Mengidentifikasi risiko *God Object*, belum terpenuhinya OCP pada `KRSValidator`, belum adanya ISP & DIP, serta ketiadaan lapisan *service* dan notifikasi asinkron.
3. **Refinement & Finalisasi Minggu 2 (`docs/perancangan-uml/validasi-dan-revisi.md`, `ADR-002`, `diagram-consistency.md`):**
   - Meningkatkan rancangan ke arsitektur **Modular Monolith** dengan **34 komponen** (25 class + 9 interface) dan **69 relasi**.
   - Memecah *God Object* `Sistem` pada draf awal Sequence KRS menjadi 8 partisipan modular; memulihkan 4 regresi struktural hasil iterasi AI Prompt 5 secara manual (`User <|-- CalonMahasiswa`, `Course --> Course`, `ProgramStudi o-- Dosen`, `Payment --> Mahasiswa`).
   - Menerapkan **5 prinsip SOLID** dan **3 Design Patterns** (*Factory* `UserFactory`, *Observer* `EventListener`/`NotificationService`, *Strategy* `ValidationRule`).
   - Terverifikasi **maksimal 7 method per class (0 God Object)**, **0 circular dependency (DAG)**, dan **100% sinkron 1-ke-1** lintas 4 diagram UML:
     - [Class Diagram Final](diagrams/class-diagram.mmd) ([gambar](diagrams/images/class-after-minggu2.png))
     - [Use Case Diagram Final](diagrams/usecase-diagram.mmd) ([gambar](diagrams/images/usecase-final.png))
     - [Sequence Diagram PMB Final](diagrams/sequence-pmb.mmd) ([gambar](diagrams/images/sequence-pmb-after.png))
     - [Sequence Diagram Validasi KRS Final](diagrams/sequence-krs.mmd) ([gambar](diagrams/images/sequence-krs-after.png))

---

## 5. Struktur Folder Repository

```text
UTS_PBO_SISTEM_INFORMASI_AKADEMIK/
├── README.md                                        # Dokumentasi utama repository GitHub UTS
├── .gitignore                                       # Pengecualian .venv, cache, DB lokal, dan .env
├── Laporan_Final_UML_UTS_PBO.pdf                    # Laporan Final UML UTS PBO (Tahap 1, 2, 3 + 4 UML Vektor A3)
│
├── diagrams/                                        # Sumber diagram Mermaid (.mmd) & hasil render PNG asli
│   ├── class-diagram.mmd                            # Class Diagram Final (34 class/interface, SOLID)
│   ├── class-diagram-minggu-1.mmd                   # Class Diagram Baseline Minggu 1 (14 class)
│   ├── class-diagram-prompt1-raw.mmd                # Output awal AI Prompt 1 (pembanding before)
│   ├── usecase-diagram.mmd                          # Use Case Diagram Final (5 aktor, include & extend)
│   ├── sequence-pmb.mmd                             # Sequence Diagram PMB Final (Happy Path + 7 alt)
│   ├── sequence-krs.mmd                             # Sequence Diagram Validasi KRS Final (Loop + 6 alt)
│   └── images/                                      # 7 PNG bukti visual before–after & diagram final
│
├── docs/                                            # Dokumentasi pendukung asli dari setiap tahap
│   ├── perancangan-uml/                             # ADR-001, ADR-002, Final-UML-diagram.pdf, analisis domain, audit & OPAR
│   ├── modul-pmb/                                   # Dokumentasi & AI Usage Log Modul PMB (Minggu 3–4)
│   └── modul-krs/                                   # ADR, OPAR, & AI Usage Log Modul KRS (Minggu 5–6)
│
├── src/                                             # Source code backend terintegrasi (Modul PMB + Modul KRS)
│   ├── alembic/                                     # Migrasi database 0001 (PMB), 0002 (NIM), 0003 (KRS)
│   ├── app/
│   │   ├── models/                                  # ORM SQLAlchemy 2.0 (PMB & KRS)
│   │   ├── routes/                                  # Endpoint REST API (/api/pmb & /api/krs)
│   │   ├── schemas/                                 # Validasi request/response Pydantic v2
│   │   ├── services/                                # PMBService, NIM Generator, KRSManager, KRS State Machine
│   │   ├── validators/                              # Chain of Responsibility 4 validator KRS
│   │   ├── database.py                              # Konfigurasi SQLite + PRAGMA foreign_keys & busy_timeout
│   │   └── main.py                                  # Entrypoint FastAPI + seeder master data otomatis
│   ├── scripts/
│   │   └── explain_prerequisite.py                  # Verifikasi EXPLAIN QUERY PLAN optimasi SQL prasyarat
│   ├── tests/                                       # 47 automated tests (PMB, race condition, KRS, 1.000 Hypothesis)
│   ├── alembic.ini
│   └── requirements.txt
│
└── video/
    └── MATERI_VIDEO_YOUTUBE_UTS_PBO.md              # Judul, deskripsi, urutan presentasi, & naskah video YouTube
```

---

## 6. Cara Membuka Diagram & Menjalankan Project

### A. Membuka Laporan & Diagram UML
- **Laporan Final PDF:** Buka [`Laporan_Final_UML_UTS_PBO.pdf`](Laporan_Final_UML_UTS_PBO.pdf) (memuat pembahasan lengkap 3 tahap beserta 4 lembar diagram UML vektor beresolusi penuh dalam format A3 Landscape).
- **Diagram Mermaid (`.mmd`):** Dapat dirender langsung oleh GitHub saat membuka file di folder `diagrams/`, melalui [Mermaid Live Editor](https://mermaid.live), atau di VS Code menggunakan ekstensi *Markdown Preview Mermaid Support*.
- **Gambar Render Asli:** Tersedia langsung pada folder `diagrams/images/`.

### B. Menjalankan Backend API (Modul PMB & Modul KRS)
Jalankan perintah berikut dari dalam folder `src/`:

```powershell
cd src

# 1. Buat dan aktifkan virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Pasang seluruh dependensi
pip install -r requirements.txt

# 3. Jalankan migrasi database (PMB + NIM + KRS)
alembic upgrade head

# 4. Jalankan server FastAPI
uvicorn app.main:app --reload
```

Setelah server aktif, dokumentasi interaktif Swagger UI tersedia di **`http://127.0.0.1:8000/docs`** (data awal `program_studi`, `jalur_masuk`, `skala_nilai`, 11 `matakuliah`, `prerequisite`, dan mahasiswa uji NIM `2025001-0001` otomatis terisi saat startup).

### C. Menjalankan Pengujian Otomatis & Verifikasi Query Plan

```powershell
cd src
$env:PYTHONPATH = "."

# Jalankan seluruh 47 unit, integration, concurrency, dan Hypothesis tests
pytest -v

# Jalankan verifikasi EXPLAIN QUERY PLAN pada query prasyarat KRS
python scripts/explain_prerequisite.py
```

---

## 7. Referensi Materi Video Presentasi

Panduan lengkap pembuatan video YouTube (judul, deskripsi siap salin, urutan presentasi 6 segmen, naskah pengerjaan, dan daftar tampilan layar) tersedia pada [`video/MATERI_VIDEO_YOUTUBE_UTS_PBO.md`](video/MATERI_VIDEO_YOUTUBE_UTS_PBO.md).
