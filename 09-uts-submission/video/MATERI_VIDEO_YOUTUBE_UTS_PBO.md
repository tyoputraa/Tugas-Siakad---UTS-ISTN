# Materi & Naskah Video YouTube — UTS Pemrograman Berorientasi Objek (PBO)

> **Catatan Transparansi:** Dokumen ini adalah materi persiapan rekaman video penjelasan pengerjaan UTS. **Video belum direkam dan belum diunggah ke YouTube.** Silakan rekam layar, suara, dan kamera (jika disyaratkan dosen) menggunakan panduan ini, unggah ke channel YouTube Anda (visibilitas *Public* atau *Unlisted* agar dapat diakses dosen), lalu lengkapi tautan asli pada `README.md` dan halaman pengumpulan EdLink.

---

## 1. Judul Video YouTube

**Judul Utama (Disarankan):**
> `UTS PBO — Perancangan UML Diagram & Implementasi Sistem Informasi Akademik (Sevima Mini): Modul PMB & Modul KRS`

**Alternatif Judul:**
1. `Presentasi UTS Pemrograman Berorientasi Objek | Sistem Informasi Akademik: UML Diagram, Modul PMB, & Modul KRS`
2. `UTS PBO — Sistem Informasi Akademik (Sevima Mini): Desain UML SOLID, Backend PMB, dan Validasi KRS`

---

## 2. Deskripsi Video YouTube (Siap Salin)

```text
Video ini merupakan penjelasan pengerjaan Ujian Tengah Semester (UTS) mata kuliah Pemrograman Berorientasi Objek (PBO) untuk proyek Sistem Informasi Akademik (Sevima Mini).

Materi yang dijelaskan mencakup tiga tahap sesuai ketentuan UTS:
1. Modul PMB (Penerimaan Mahasiswa Baru) — Perancangan alur UML & implementasi backend FastAPI/SQLAlchemy/Alembic (registrasi, persetujuan idempotent, generator NIM YYYYKKK-NNNN, proteksi race condition SQLite, cek status, dan statistik).
2. Modul KRS (Kartu Rencana Studi) — Perancangan alur validasi UML & implementasi 5 tabel relasional, Chain of Responsibility 4 validator (duplikasi, maks 24 SKS, bentrok jadwal, prasyarat minimal nilai C via SQL NOT EXISTS), State Machine (DRAFT, SUBMITTED, APPROVED, REVISION), serta pengujian 47 automated tests termasuk 1.000 contoh Hypothesis.
3. Proses Perancangan UML Diagram Sistem Informasi Akademik — Evolusi desain dari Minggu 1 (14 class) ke Minggu 2 (34 class/interface Modular Monolith), penerapan 5 prinsip SOLID, Design Patterns (Factory, Observer, Strategy), refactor anti-God Object, verifikasi 0 circular dependency (DAG), dan penjelasan 4 diagram UML final.

Tautan Pengumpulan UTS:
- Laporan Final UML Diagram (PDF): https://github.com/tyoputraa/Tugas-Siakad---UTS-ISTN/blob/main/Laporan_Final_UML_UTS_PBO.pdf
- Repository GitHub: https://github.com/tyoputraa/Tugas-Siakad---UTS-ISTN

Timestamps:
00:00 - Pembukaan & Pengenalan Sistem Informasi Akademik (Sevima Mini)
01:30 - Tahap 1: Penjelasan Modul PMB (Desain UML & Implementasi Backend)
04:30 - Tahap 2: Penjelasan Modul KRS (Validasi, State Machine, SQL & Testing)
08:00 - Tahap 3: Proses Perancangan UML Diagram (Evolusi, SOLID & Audit)
10:30 - Penjelasan 4 Diagram UML Final & Hubungan Antar Class
13:00 - Kesimpulan & Penutup

Identitas Mahasiswa:
- Nama: Zulkarnaen Putra Prasetyo
- NIM: 251636001
- Kelas: A
- Mata Kuliah: Pemrograman Berorientasi Objek (PBO)
- Dosen Pengampu: Akhmad Daniel Sembiring, ST., MT.
```

---

## 3. Urutan Presentasi & Estimasi Durasi (±13–15 Menit)

| Urutan | Segmen Presentasi | Estimasi Durasi | Fokus Utama |
| :-: | :--- | :-: | :--- |
| **1** | **Pengenalan Project Sistem Informasi Akademik** | ±1,5 menit | Identitas diri, gambaran proyek *Sevima Mini*, 3 tahap UTS sesuai instruksi EdLink, dan struktur repository. |
| **2** | **Penjelasan Modul PMB (Tahap 1)** | ±3 menit | Alur UML Sequence PMB (7 *alt*, *async* notifikasi) + kode nyata 3 tabel, generator NIM `YYYYKKK-NNNN`, idempotency, race condition (`BEGIN IMMEDIATE`), dan demo endpoint/Swagger. |
| **3** | **Penjelasan Modul KRS (Tahap 2)** | ±3,5 menit | Alur UML Sequence KRS + kode nyata 5 tabel, *Chain of Responsibility* 4 validator, *State Machine* 4 status, query SQL `NOT EXISTS` + `EXPLAIN QUERY PLAN`, serta hasil 47 test + 1.000 contoh Hypothesis. |
| **4** | **Proses Perancangan UML Diagram (Tahap 3)** | ±2,5 menit | Evolusi Minggu 1 (14 class) → Audit `review-minggu-1.md` → Refinement Minggu 2 (34 komponen SOLID), refactor *God Object* `Sistem`, pemulihan 4 regresi AI, dan konsistensi UML vs implementasi. |
| **5** | **Penjelasan Diagram UML Final** | ±2,5 menit | Menampilkan `Laporan_Final_UML_UTS_PBO.pdf` pada 4 halaman diagram vektor A3 (Class, Use Case, Sequence PMB, Sequence KRS) serta relasi utama (*Inheritance, Composition, Aggregation, Association*, DAG 0 siklus). |
| **6** | **Kesimpulan & Penutup** | ±1 menit | Rangkuman capaian seluruh tahap UTS, kesiapan repository GitHub, dan penutup. |

---

## 4. Daftar Bagian Project yang Perlu Ditampilkan Saat Merekam

Siapkan jendela/tab berikut sebelum menekan tombol *Record* (resolusi minimal 1080p, zoom font 125%–150%, matikan notifikasi *Do Not Disturb*):

### A. PDF Viewer
1. **`Laporan_Final_UML_UTS_PBO.pdf`** — Tampilkan Cover, ringkasan Bab 1–4, dan zoom pada **4 lembar Diagram UML Final A3 Landscape** (Class Diagram Final, Use Case Diagram Final, Sequence Diagram PMB, Sequence Diagram Validasi KRS).

### B. VS Code (Membuka Folder `UTS_PBO_SISTEM_INFORMASI_AKADEMIK`)
2. **`README.md`** & panel Explorer — Tunjukkan struktur folder rapi (`diagrams/`, `docs/`, `src/`, `video/`, `Laporan_Final_UML_UTS_PBO.pdf`).
3. **File Modul PMB (`src/`):**
   - `src/app/models/calon_mahasiswa.py`, `program_studi.py`, `jalur_masuk.py`
   - `src/app/services/nim_generator.py` (format `YYYYKKK-NNNN`)
   - `src/app/services/pmb_service.py` (sorot `BEGIN IMMEDIATE`, pengecekan idempotency, retry)
   - `src/app/routes/pmb.py` (4 endpoint `/api/pmb/*`)
4. **File Modul KRS (`src/`):**
   - `src/app/models/krs.py` (5 tabel + FK `krs.nim -> calon_mahasiswa.nim`)
   - `src/app/validators/krs_validators.py` (sorot `Validator` ABC, `DuplicateValidator`, `SKSValidator`, `ConflictValidator`, `PrerequisiteValidator`, query `NOT EXISTS`, dan `build_chain()`)
   - `src/app/services/krs_state.py` (matriks `ALLOWED_TRANSITIONS`)
   - `src/app/services/krs_service.py` (`KRSManager`) & `src/app/routes/krs.py` (7 endpoint `/api/krs/{nim}/*`)
5. **File Dokumentasi Perancangan UML (`docs/perancangan-uml/` & `diagrams/`):**
   - `docs/perancangan-uml/review-minggu-1.md` & `validasi-dan-revisi.md`
   - `docs/perancangan-uml/diagram-consistency.md`
   - Galeri perbandingan visual di `diagrams/images/` (`class-before-minggu1.png` vs `class-after-minggu2.png`, `sequence-krs-before.png` vs `sequence-krs-after.png`).

### C. Terminal & Browser (Demo Nyata)
6. **Terminal di folder `src/`:**
   - Jalankan `pytest -v` (tunjukkan seluruh **47 test PASSED**, termasuk `test_race_condition` dan `test_total_sks_never_exceeds_limit_hypothesis`).
   - Jalankan `python scripts/explain_prerequisite.py` (tunjukkan output `SEARCH ... USING INDEX` tanpa *full table scan*).
7. **Browser membuka Swagger UI (`http://127.0.0.1:8000/docs`):**
   - Perlihatkan 4 endpoint tag **PMB** dan 7 endpoint tag **KRS**; uji cepat `GET /api/pmb/stats` dan `GET /api/krs/2025001-0001`.

---

## 5. Naskah Penjelasan Pengerjaan (6 Bagian)

### Bagian 1 — Pengenalan Project Sistem Informasi Akademik (±1,5 menit)
**[Tampilkan di layar]:** `README.md` di VS Code dan Cover `Laporan_Final_UML_UTS_PBO.pdf`.

**[Naskah Narasi]:**
> "Assalamu'alaikum / Halo semuanya. Perkenalkan saya **Zulkarnaen Putra Prasetyo** dengan NIM **251636001** dari **Kelas A**, mata kuliah Pemrograman Berorientasi Objek yang diampu oleh Bapak **Akhmad Daniel Sembiring, ST., MT.**
>
> Pada video ini saya akan memaparkan hasil pengerjaan **UTS mata kuliah Pemrograman Berorientasi Objek (PBO)** untuk proyek **Sistem Informasi Akademik (Sevima Mini)**.
>
> Sesuai instruksi UTS pada EdLink, pengerjaan ini mencakup tiga tahap utama yang saling terintegrasi, yaitu: pertama **Modul PMB (Penerimaan Mahasiswa Baru)**, kedua **Modul KRS (Kartu Rencana Studi)**, dan ketiga **Proses Perancangan UML Diagram Sistem Informasi Akademik** yang menghasilkan laporan final UML PDF.
>
> Proyek ini tidak dibangun secara terpisah-pisah, melainkan berawal dari perancangan desain UML berbasis arsitektur **Modular Monolith** dan prinsip **SOLID** pada Minggu 1–2, lalu diturunkan langsung menjadi backend REST API menggunakan **FastAPI**, **SQLAlchemy 2.0**, **Alembic**, dan **SQLite** pada Minggu 3 sampai Minggu 6. Di layar saat ini terlihat struktur repository pengumpulan UTS yang berisi laporan final PDF, sumber diagram Mermaid beserta hasil rendernya, dokumentasi ADR/OPAR, dan source code backend lengkap beserta suite pengujiannya."

---

### Bagian 2 — Penjelasan Modul PMB (±3 menit)
**[Tampilkan di layar]:** `diagrams/images/sequence-pmb-after.png`, kemudian buka `src/app/models/calon_mahasiswa.py`, `src/app/services/nim_generator.py`, `src/app/services/pmb_service.py`, `src/app/routes/pmb.py`, dan Swagger UI tag **PMB**.

**[Naskah Narasi]:**
> "Kita masuk ke tahap pertama, yaitu **Modul PMB (Penerimaan Mahasiswa Baru)**.
>
> Secara desain pada **Sequence Diagram PMB**, alur dibagi menjadi dua fase dengan 7 partisipan sinkron (`CalonMahasiswa`, `Admin`, `PMBService`, `PMBRepository`, `UserFactory`, `Mahasiswa`, dan `NotificationService`). Fase pertama adalah pendaftaran calon mahasiswa, validasi formulir, dan penyimpanan data; fase kedua adalah verifikasi berkas oleh Admin, pembuatan data mahasiswa dan NIM melalui `UserFactory.generateNIM()`, serta pengiriman notifikasi secara **asynchronous** (`-)`) sehingga gangguan email tidak membatalkan pendaftaran yang sudah sah tersimpan. Diagram ini dilengkapi 7 *alternate flow* (`alt`) untuk menangani berbagai kondisi gagal.
>
> Kemudian pada implementasi nyatanya di folder `src/`, modul PMB dibangun dengan **3 tabel database** melalui 2 skrip migrasi Alembic (`0001` dan `0002`), yaitu `program_studi`, `jalur_masuk`, dan `calon_mahasiswa`. Pada `calon_mahasiswa`, kita menerapkan constraint ketat seperti `unique` pada `email` dan `nim`, `ForeignKey` dengan `ondelete="RESTRICT"`, serta `CheckConstraint` untuk status (`pending`, `approved`, `rejected`) dan format nomor telepon Indonesia.
>
> Di `nim_generator.py`, NIM dibentuk otomatis dengan format **`YYYYKKK-NNNN`**—misalnya `2025001-0001` untuk tahun 2025, kode prodi `001` Teknik Informatika, dan urutan `0001`.
>
> Dua hal kritis yang kami jaga di `pmb_service.py` pada endpoint `PUT /api/pmb/approve/{id}` adalah:
> 1. **Idempotency:** jika pendaftar yang sudah `approved` di-approve kembali, sistem tidak membuat NIM baru melainkan tetap mengembalikan NIM yang sama.
> 2. **Keamanan Race Condition:** kami mengaktifkan `PRAGMA busy_timeout=5000`, memulai transaksi dengan `BEGIN IMMEDIATE` di SQLite, melindungi kolom `nim` dengan `UniqueConstraint`, dan memasang retry otomatis jika terjadi konflik konkurensi.
>
> Modul PMB mengekspos 4 endpoint utama: `POST /api/pmb/register`, `PUT /api/pmb/approve/{id}`, `GET /api/pmb/status/{id}`, dan `GET /api/pmb/stats` yang seluruhnya telah diuji melalui **34 automated tests**, termasuk pengujian konkurensi 6 thread bersamaan pada `test_race_condition`."

---

### Bagian 3 — Penjelasan Modul KRS (±3,5 menit)
**[Tampilkan di layar]:** `diagrams/images/sequence-krs-after.png`, kemudian buka `src/app/models/krs.py`, `src/app/validators/krs_validators.py`, `src/app/services/krs_state.py`, `src/app/services/krs_service.py`, `src/app/routes/krs.py`, lalu jalankan `pytest -v` dan `python scripts/explain_prerequisite.py` di terminal.

**[Naskah Narasi]:**
> "Tahap kedua adalah **Modul KRS (Kartu Rencana Studi)** yang dibangun langsung di atas Modul PMB.
>
> Pada **Sequence Diagram Validasi KRS**, pengajuan KRS melalui 8 partisipan modular (`Mahasiswa`, `KRSManager`, `KRSValidator`, `CourseRepository`, `EnrollmentRepository`, `ScheduleService`, `NotificationService`, dan `DosenPA`). Diagram ini menampilkan `loop` pengecekan setiap mata kuliah, *self-call* `hitungTotalSKS()` untuk batas maksimal **24 SKS**, pengecekan prasyarat, *double enrollment*, dan bentrok jadwal, serta 6 cabang *alternate flow*.
>
> Pada implementasi nyatanya, migrasi Alembic `0003` menambahkan **5 tabel relasional baru**: `skala_nilai`, `matakuliah`, `prerequisite`, `krs`, dan `krs_detail`, di mana tabel `krs` terhubung langsung melalui *foreign key* `krs.nim` ke `calon_mahasiswa.nim` dari Modul PMB.
>
> Arsitektur logika bisnis KRS menerapkan dua pola desain utama:
> 1. **Chain of Responsibility** pada `krs_validators.py` dengan kelas abstrak `Validator` yang merangkai 4 validator berurutan: `DuplicateValidator` → `SKSValidator` (maksimal 24 SKS) → `ConflictValidator` (irisan hari & jam) → `PrerequisiteValidator` (kelulusan prasyarat minimal nilai C di semester sebelumnya). Khusus untuk prasyarat, kami menggunakan query SQL **`NOT EXISTS`** yang membandingkan bobot mutu `skala_nilai` dengan indeks komposit. Saat kita jalankan `scripts/explain_prerequisite.py`, hasilnya menunjukkan seluruh pencarian menggunakan **`SEARCH ... USING INDEX`** tanpa *full table scan*.
> 2. **Explicit State Machine** pada `krs_state.py` untuk menjaga siklus hidup KRS: hanya mengizinkan `DRAFT -> SUBMITTED`, `SUBMITTED -> APPROVED`, `SUBMITTED -> REVISION`, dan `REVISION -> SUBMITTED`. Lompatan ilegal seperti `DRAFT -> APPROVED` langsung ditolak oleh `InvalidStateTransitionError`.
>
> Seluruh mutasi di `KRSManager` dibungkus transaksi atomik `BEGIN IMMEDIATE` dan diekspos melalui **7 endpoint REST API** (`/api/krs/{nim}/courses`, `DELETE`, `GET`, `/validate`, `/submit`, `/approve`, dan `/revision`).
>
> Sekarang mari kita lihat hasil eksekusi **`pytest -v`** di terminal: seluruh **47 test lulus**—34 test Modul PMB dan 13 test Modul KRS—termasuk **property-based testing menggunakan Hypothesis dengan 1.000 contoh kombinasi acak** yang memverifikasi bahwa total SKS tidak pernah melebihi batas 24 SKS."

---

### Bagian 4 — Proses Perancangan UML Diagram (±2,5 menit)
**[Tampilkan di layar]:** `docs/perancangan-uml/review-minggu-1.md`, galeri `diagrams/images/` (`class-before-minggu1.png` vs `class-after-minggu2.png`, `sequence-krs-before.png` vs `sequence-krs-after.png`), dan `docs/perancangan-uml/validasi-dan-revisi.md`.

**[Naskah Narasi]:**
> "Tahap ketiga adalah **Proses Perancangan UML Diagram Sistem Informasi Akademik**, yang memperlihatkan bagaimana desain tidak dibuat sekali jadi, melainkan melalui analisis, audit, dan perbaikan sistematis.
>
> Pada **Minggu 1**, kami melakukan analisis domain (ekstraksi kata benda dan kata kerja) dari 6 modul Sevima Mini dan menyusun fondasi **14 class awal**—mulai dari kelas abstrak `User`, 5 class inti (`Course`, `Enrollment`, `Schedule`, `Grade`, `Payment`), hingga `ProgramStudi`, `Attendance`, `KRSValidator`, dan `TranscriptService`—yang dituangkan dalam **ADR-001**.
>
> Memasuki **Minggu 2**, kami mengaudit desain Minggu 1 di `review-minggu-1.md`. Terlihat beberapa celah: `KRSValidator` masih me-*hardcode* aturan validasi (belum OCP), belum ada abstraksi repository (DIP) dan segregasi interface (ISP), serta pada draf awal Sequence KRS (`sequence-krs-before.png`), seluruh logika sempat menumpuk pada satu partisipan **God Object** bernama `Sistem`.
>
> Melalui proses *refinement* yang dicatat dalam **ADR-002** dan **OPAR**, kami melakukan tiga perbaikan kunci:
> 1. Memecah *God Object* ke arsitektur **Modular Monolith** dengan 6 service modular (`PMBService`, `KRSManager`, `KRSValidator`, `ScheduleService`, `TranscriptService`, `NotificationService`) sehingga jumlah method tertinggi hanya **7 method** per class.
> 2. Menerapkan kelima prinsip **SOLID** dan 3 pola desain (**Factory** pada `UserFactory`, **Observer** pada `EventListener`/`NotificationService`, dan **Strategy** pada `ValidationRule`).
> 3. Melakukan audit manual ketat: saat iterasi AI sempat menimbulkan 4 regresi struktural (seperti melepas pewarisan `CalonMahasiswa` dari `User` dan mengembalikan `Payment` menjadi *composition*), keempatnya berhasil dideteksi dan dipulihkan, lalu disinkronkan 1-ke-1 lintas 4 diagram pada `diagram-consistency.md`.
>
> Dalam laporan UTS, kami juga memetakan secara transparan keselarasan dan penyesuaian antara desain konseptual UML dengan kode implementasi PMB & KRS—misalnya pemetaan *Strategy* di UML ke *Chain of Responsibility* di kode KRS yang sama-sama menjaga prinsip OCP dan keempat aturan bisnis KRS."

---

### Bagian 5 — Penjelasan Diagram Final (±2,5 menit)
**[Tampilkan di layar]:** `Laporan_Final_UML_UTS_PBO.pdf` — buka 4 halaman diagram vektor A3 Landscape satu per satu sambil zoom secukupnya, lalu tunjukkan tabel Bab 6 (Penjelasan Hubungan Antar Class).

**[Naskah Narasi]:**
> "Sekarang saya tunjukkan **4 Diagram UML Final** yang telah disatukan dalam **`Laporan_Final_UML_UTS_PBO.pdf`** dalam format vektor A3 Landscape agar seluruh teks dan panah terbaca tajam tanpa terpotong:
>
> 1. **Class Diagram Final (34 Komponen, 69 Relasi):**
>    - Menerapkan *Inheritance* dari `User <<abstract>>` ke `Mahasiswa`, `Dosen`, `Admin`, dan `CalonMahasiswa`, serta *Realization* interface ISP (`IPengisiKRS`, `IPenyetujuKRS`, `IPenilai`), `ValidationRule`, `EventListener`, dan `NotificationChannel`.
>    - Menggunakan *Composition* (`*--`) secara tepat hanya pada kepemilikan kuat: `Course 1 *-- 1..* Schedule` dan `Enrollment 1 *-- 0..1 Grade` (nilai selalu terikat pada pendaftaran MK, bukan langsung ke Mahasiswa).
>    - Menggunakan *Aggregation* (`o--`) pada `ProgramStudi` terhadap `Dosen`, `Mahasiswa`, dan `Course`, serta `KRSValidator` terhadap `ValidationRule`.
>    - Seluruh relasi transaksi (`Enrollment --> Mahasiswa`, `Enrollment --> Course`, `Payment --> Mahasiswa`, `Dosen --> Schedule`) dibuat searah sehingga membentuk **Directed Acyclic Graph (DAG) dengan 0 circular dependency**.
> 2. **Use Case Diagram Final:** Menampilkan 5 aktor di luar *system boundary* **Sevima Mini**, dengan 7 relasi `«include»` wajib (seperti `Mengisi KRS` meng-include 4 pengecekan validasi, dan `Approve Pendaftaran PMB` meng-include pembuatan data mahasiswa & NIM) serta 2 relasi `«extend»` kondisional (`Ajukan Revisi KRS` ke `Approve KRS`, dan `Bayar Denda Keterlambatan` ke `Melakukan Pembayaran SPP`).
> 3. **Sequence Diagram PMB Final** dan **Sequence Diagram Validasi KRS Final:** Keduanya terverifikasi 100% sinkron 1-ke-1 pada nama partisipan, nama method, dan parameter terhadap Class Diagram Final."

---

### Bagian 6 — Kesimpulan & Penutup (±1 menit)
**[Tampilkan di layar]:** Halaman Bab 7 (Kesimpulan) di `Laporan_Final_UML_UTS_PBO.pdf` dan struktur folder `UTS_PBO_SISTEM_INFORMASI_AKADEMIK`.

**[Naskah Narasi]:**
> "Sebagai kesimpulan, seluruh rangkaian tugas UTS PBO untuk **Sistem Informasi Akademik (Sevima Mini)** telah tersusun secara utuh dan terverifikasi—mulai dari proses perancangan 4 diagram UML berbasis SOLID yang bebas *God Object* dan bebas *circular dependency*, hingga implementasi nyata **Modul PMB** dan **Modul KRS** dengan 8 tabel terintegrasi, 11 endpoint REST API, dan 47 pengujian otomatis yang seluruhnya lulus.
>
> Seluruh laporan PDF final, diagram UML, dokumentasi, dan source code tersedia lengkap pada repository GitHub yang tautannya saya cantumkan di deskripsi video dan halaman EdLink.
>
> Terima kasih atas perhatiannya, mohon maaf apabila ada kekurangan. Wassalamu'alaikum / Sampai jumpa!"

---

## 6. Checklist Persiapan Rekaman & Pengumpulan EdLink

### Checklist Sebelum Merekam
- [ ] Mikrofon diuji 10 detik: suara jernih, volume stabil, minim noise latar.
- [ ] Webcam/kamera (jika disyaratkan) aktif di sudut layar tanpa menutupi teks diagram/kode.
- [ ] Server lokal `uvicorn app.main:app --reload` sudah berjalan di tab terminal tersendiri jika ingin mendemokan Swagger UI secara langsung.
- [ ] File `Laporan_Final_UML_UTS_PBO.pdf`, `README.md`, kode `src/`, dan terminal sudah siap dibuka.

### Template Teks Pengumpulan di EdLink (Isi Setelah Upload Manual)
```text
Pengumpulan UTS Pemrograman Berorientasi Objek (PBO) — Sistem Informasi Akademik (Sevima Mini)

1. Link File PDF Laporan Final UML Diagram:
   https://github.com/tyoputraa/Tugas-Siakad---UTS-ISTN/blob/main/Laporan_Final_UML_UTS_PBO.pdf

2. Link Video YouTube Penjelasan Pengerjaan:
   [Tempel link video YouTube Anda — pastikan Public atau Unlisted]

3. Link Repository GitHub:
   https://github.com/tyoputraa/Tugas-Siakad---UTS-ISTN

Cakupan Tahap dalam Laporan, Video, dan Repository:
- Tahap 1: Modul PMB (Penerimaan Mahasiswa Baru)
- Tahap 2: Modul KRS (Kartu Rencana Studi)
- Tahap 3: Proses Perancangan UML Diagram Sistem Informasi Akademik
```
