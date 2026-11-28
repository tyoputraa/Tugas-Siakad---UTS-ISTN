# Tugas PBO Minggu 2 — Refinement & Skenario UML Sistem Akademis Sevima Mini

**Mata Kuliah:** Pemrograman Berorientasi Objek (PBO)  
**Tahap:** Minggu 2 — Refinement & Skenario (Kelanjutan Proyek Minggu 1)  
**Proyek:** **Sevima Mini** (Sistem Informasi Akademik Sederhana)  
**Arsitektur:** Modular Monolith berbasis SOLID (*Factory, Observer, Strategy*)

> **Catatan Ruang Lingkup:** Repository ini berisi paket lengkap desain UML Minggu 1 & Minggu 2 (tanpa implementasi kode backend/database yang baru dimulai pada Minggu 3–4). Folder proyek Minggu 1 (`PBO-Minggu-01`) tetap dipertahankan utuh, sementara salinan artefak dasarnya juga disematkan di sini sebagai pembanding *before–after*.

---

## 1. Deskripsi Proyek Sevima Mini

**Sevima Mini** adalah sistem informasi akademik untuk perguruan tinggi skala kecil yang mencakup enam modul utama:
1. **PMB (Penerimaan Mahasiswa Baru):** Pendaftaran calon mahasiswa, unggah & verifikasi berkas, persetujuan/penolakan admin, pembuatan akun mahasiswa & NIM via `UserFactory`, serta notifikasi akun *asynchronous*.
2. **KRS (Kartu Rencana Studi):** Pengambilan mata kuliah dengan validasi batas maksimal **24 SKS**, prasyarat, bebas jadwal bentrok, bebas pendaftaran ganda, pengumpulan seluruh error validasi sekaligus, serta persetujuan Dosen PA.
3. **Jadwal & Ruangan:** Pengaturan hari, jam mulai/selesai, ruangan, dosen pengampu, dan deteksi bentrok jadwal melalui `ScheduleService`.
4. **Nilai & Transkrip:** Input nilai oleh dosen (`IPenilai`), penyimpanan `Grade` pada `Enrollment`, dan perhitungan IPS/IPK serta transkrip melalui `TranscriptService`.
5. **Keuangan / Pembayaran SPP:** Pencatatan tagihan SPP, batas bayar, denda keterlambatan (*extend*), dan status pelunasan pada `Payment`.
6. **Presensi QR Code:** Pencatatan kehadiran mahasiswa berdasarkan jadwal kuliah aktif (`Attendance`).

---

## 2. Tujuan Tugas Minggu 2

- Mengaudit dan merevisi Class Diagram Minggu 1 berdasarkan skenario perilaku nyata ([`docs/review-minggu-1.md`](docs/review-minggu-1.md)).
- Merancang **Use Case Diagram** lengkap dengan *system boundary*, 5 aktor, serta relasi `<<include>>` dan `<<extend>>` berarah tepat.
- Merancang **Sequence Diagram PMB** dan **Sequence Diagram Validasi KRS** lengkap dengan *happy path*, `loop`, *self-call*, *alternate flow* (`alt`), dan pembedaan pesan *synchronous* (`->>`) vs *asynchronous* (`-)`).
- Memecah potensi *God Object*, menerapkan kelima prinsip **SOLID** (*S-O-L-I-D*), dan mengintegrasikan pola desain **Factory**, **Observer**, serta **Strategy**.
- Memastikan sinkronisasi 1-ke-1 seluruh diagram ([`docs/diagram-consistency.md`](docs/diagram-consistency.md)) dan mendokumentasikan proses secara transparan sesuai **AI-First Development Charter**.

---

## 3. Ringkasan 4 Diagram UML Final

### A. Class Diagram Final — [`diagrams/class-diagram.mmd`](diagrams/class-diagram.mmd)
- Berisi **34 komponen** (25 class + 9 interface) dan **69 relasi** dengan arsitektur *Modular Monolith*.
- Mempertahankan seluruh 10 class inti & domain dari Minggu 1 (`User` abstrak, `Mahasiswa`, `Dosen`, `Admin`, `CalonMahasiswa`, `Course`, `Enrollment`, `Schedule`, `Grade`, `Payment` + `denda`/`batasBayar`, `ProgramStudi`, `Attendance`).
- Menambahkan 6 service modular (`PMBService`, `KRSManager`, `KRSValidator`, `ScheduleService`, `TranscriptService`, `NotificationService`), 3 repository interface (`PMBRepository`, `CourseRepository`, `EnrollmentRepository`), `UserFactory`, `ValidationRule` (4 strategi + `ValidationResult`), `EventListener`, `NotificationChannel` (`EmailNotificationChannel`), serta 3 interface ISP (`IPengisiKRS`, `IPenyetujuKRS`, `IPenilai`).
- **Terverifikasi:** Maksimal **7 method** per class (0 *God Object*), 100% *visibility modifier* lengkap (`-password` & `-ipk` private), dan **0 *circular dependency*** (DAG).

### B. Use Case Diagram Final — [`diagrams/usecase-diagram.mmd`](diagrams/usecase-diagram.mmd)
- Menggunakan *system boundary* **`Sevima Mini`** dengan seluruh 5 aktor di luar boundary (`Mahasiswa`, `Dosen / Dosen PA`, `Admin Akademik`, `Calon Mahasiswa`, dan `Sistem PMB`).
- **7 Relasi `<<include>>` (wajib, base → included):** `Mengisi KRS` → `Cek Prasyarat`, `Cek Batas SKS (Maks 24)`, `Cek Jadwal Bentrok`, `Cek Pendaftaran Ganda`; `Mendaftar Calon Mahasiswa` → `Mengisi Formulir PMB`, `Mengunggah Berkas PMB`; `Approve Pendaftaran PMB` → `Membuat Data Mahasiswa Baru & NIM`.
- **2 Relasi `<<extend>>` (kondisional, extension → base):** `Ajukan Revisi KRS` → `Approve KRS` (jika ditolak Dosen PA); `Bayar Denda Keterlambatan` → `Melakukan Pembayaran SPP` (jika terlambat).

### C. Sequence Diagram PMB — [`diagrams/sequence-pmb.mmd`](diagrams/sequence-pmb.mmd)
- **7 Participant Sinkron:** `CalonMahasiswa`, `Admin`, `PMBService`, `PMBRepository`, `UserFactory`, `Mahasiswa`, `NotificationService`.
- **Happy Path (13 langkah):** Pendaftaran formulir & berkas → simpan calon & terbitkan nomor pendaftaran → verifikasi & persetujuan Admin → `UserFactory.buatMahasiswa()` + `generateNIM(tahun, kodeProdi)` → simpan `Mahasiswa` → kirim event *asynchronous* (`-)`) ke `NotificationService` → kirim email NIM & akun.
- **7 Alternate Flow (`alt`):** Formulir tidak lengkap, data tidak valid, gagal simpan calon, berkas tidak lengkap, ditolak admin, gagal buat/simpan objek mahasiswa, dan email gagal dikirim (terisolasi dengan *log & retry* tanpa membatalkan akun mahasiswa).

### D. Sequence Diagram Validasi KRS — [`diagrams/sequence-krs.mmd`](diagrams/sequence-krs.mmd)
- **8 Participant Sinkron:** `Mahasiswa`, `KRSManager`, `KRSValidator`, `CourseRepository`, `EnrollmentRepository`, `ScheduleService`, `NotificationService`, `DosenPA (Dosen)`.
- **Happy Path & Validasi Kolektif:** `Mahasiswa` submit KRS ke `KRSManager` → delegasi ke `KRSValidator` → `loop` cek prasyarat, double enrollment, dan jadwal tiap MK → *self-call* `hitungTotalSKS()` cek batas maksimal 24 SKS → `ScheduleService.cekJadwalBentrok()` → seluruh kesalahan dikumpulkan dalam satu `ValidationResult` → jika valid, simpan status `Pending Approval` via `simpanKRSPending()` & kirim notifikasi *asynchronous* (`-)`) ke `DosenPA`.
- **6 Alternate Flow (`alt`):** Prasyarat tidak terpenuhi, total SKS > 24, jadwal bentrok, double enrollment, KRS gagal disimpan, dan semua validasi berhasil.

---

## 4. Penerapan 5 Prinsip SOLID

| Prinsip | Penerapan Nyata pada Sevima Mini |
| :--- | :--- |
| **S — Single Responsibility** | Setiap class/service hanya memiliki satu fokus (`PMBService`, `KRSManager`, `KRSValidator`, `ScheduleService`, `TranscriptService`, `NotificationService`, `UserFactory`). Tidak ada *God Object* `SistemAkademik`. |
| **O — Open/Closed** | Validasi KRS dapat diperluas dengan aturan baru (mis. cek tunggakan SPP) cukup dengan membuat implementasi baru `ValidationRule` dan mendaftarkannya melalui `KRSValidator.tambahRule()` tanpa mengubah `KRSValidator` maupun `KRSManager`. |
| **L — Liskov Substitution** | Seluruh turunan `User` (`Mahasiswa`, `Dosen`, `Admin`, `CalonMahasiswa`) dapat menggantikan `User` secara konsisten; tidak ada method khusus peran seperti `hitungIPK()` pada `User`. |
| **I — Interface Segregation** | Interface peran dipecah kecil (`IPengisiKRS`, `IPenyetujuKRS`, `IPenilai`) agar `Mahasiswa` tidak dipaksa mengimplementasikan `inputNilai()` dan `Dosen` bisa mengimplementasikan dua peran sekaligus. |
| **D — Dependency Inversion** | Service tingkat tinggi bergantung pada abstraksi interface (`PMBRepository`, `CourseRepository`, `EnrollmentRepository`, `ValidationRule`, `EventListener`, `NotificationChannel`), bukan detail database atau SMTP. |

---

## 5. Penerapan Design Patterns

1. **Factory Pattern (`UserFactory`):** Memusatkan logika pembuatan objek `Mahasiswa` beserta pembangkitan NIM (`generateNIM(tahun, kodeProdi)`) dan akun turunan `User` lainnya agar tidak tersebar dalam percabangan `if/else` di `PMBService`.
2. **Observer Pattern (`EventListener` & `NotificationService`):** `PMBService` dan `KRSManager` memancarkan event (`PMB_APPROVED`, `PMB_REJECTED`, `KRS_SUBMITTED`) ke daftar `EventListener` secara *asynchronous*. Penambahan subscriber baru (misal audit log atau perubahan jadwal pada Minggu 7–8) tidak memerlukan perubahan pada service penerbit.
3. **Strategy Pattern (`ValidationRule`):** Empat aturan validasi KRS (`PrerequisiteValidationRule`, `CreditLimitValidationRule`, `ScheduleConflictValidationRule`, `DuplicateEnrollmentValidationRule`) dienkapsulasi sebagai strategi terpisah yang dieksekusi oleh `KRSValidator`.

---

## 6. Tautan Cepat Seluruh Diagram & Dokumen Final

### Diagram UML (Mermaid)
- [Class Diagram Final (Minggu 2)](diagrams/class-diagram.mmd)
- [Class Diagram Baseline (Minggu 1 — Pembanding)](diagrams/class-diagram-minggu-1.mmd)
- [Use Case Diagram Final](diagrams/usecase-diagram.mmd)
- [Sequence Diagram PMB](diagrams/sequence-pmb.mmd)
- [Sequence Diagram Validasi KRS](diagrams/sequence-krs.mmd)

### Laporan PDF Final & Dokumentasi
- **[Final UML Diagrams PDF (4 Diagram Vektor A3 Landscape)](docs/Final-UML-diagram.pdf)**
- **[ADR-002: Refinement Arsitektur Sevima Mini (PDF)](docs/ADR-002-refinement.pdf)**
- [ADR-001: Keputusan Arsitektur Minggu 1 (PDF — Preserved)](docs/ADR-001-architecture-decisions.pdf)
- [Review Project Minggu 1](docs/review-minggu-1.md)
- [Laporan Sinkronisasi Lintas 3 Diagram](docs/diagram-consistency.md)
- [Audit SOLID, Refactor God Object & Revisi Manual](docs/validasi-dan-revisi.md)
- [AI Usage Log (7 Prompt Terbaik + Tabel Revisi)](prompts/ai-usage-log.md)
- [Dokumentasi OPAR (Observe, Plan, Act, Reflect)](docs/OPAR.md)
- [Bukti Visual Before–After (7 Gambar Render)](screenshots/before-after/README.md)
- [Naskah Video Tutorial 14 Segmen & Checklist](video/video-script.md)

---

## 7. Struktur Folder Repository

```text
PBO-Minggu-02/
├── diagrams/
│   ├── class-diagram.mmd                    # Class Diagram final Minggu 2 (SOLID + Patterns)
│   ├── class-diagram-minggu-1.mmd           # Baseline Class Diagram Minggu 1 (preserved)
│   ├── usecase-diagram.mmd                  # Use Case Diagram final (Sevima Mini)
│   ├── sequence-pmb.mmd                     # Sequence Diagram PMB (Happy Path + 7 Alt)
│   └── sequence-krs.mmd                     # Sequence Diagram KRS (Loop + 6 Alt)
├── prompts/
│   └── ai-usage-log.md                      # 7 prompt terbaik, tabel AI vs revisi manual
├── docs/
│   ├── analisis-domain.md                   # Analisis domain Minggu 1 (preserved)
│   ├── review-minggu-1.md                   # Audit & identifikasi kesenjangan Minggu 1
│   ├── diagram-consistency.md               # Verifikasi sinkronisasi 1-ke-1 lintas 4 diagram
│   ├── validasi-dan-revisi.md               # Audit SOLID, anti-God Object, & revisi manual
│   ├── OPAR.md                              # Observe, Plan, Act, Reflect Minggu 2
│   ├── ADR-001-architecture-decisions.pdf   # ADR Minggu 1 (preserved)
│   ├── ADR-002-refinement.pdf               # ADR-002 Refinement Arsitektur (3 hal A4)
│   └── Final-UML-diagram.pdf                # Paket PDF Final 4 Diagram UML (5 hal A3 Landscape)
├── screenshots/
│   └── before-after/                        # 7 PNG hasil render nyata before vs after
├── video/
│   └── video-script.md                      # Naskah video tutorial 14 segmen + checklist
├── .gitignore
└── README.md
```

---

## 8. Tautan Pengumpulan (Diisi Setelah Unggah Manual)

> Tautan berikut sengaja dibiarkan kosong hingga mahasiswa benar-benar melakukan *push* ke GitHub dan mengunggah rekaman video ke YouTube.

- **Repository GitHub:** `[Tambahkan URL GitHub setelah git push berhasil]`
- **Video Tutorial YouTube:** `[Tambahkan URL YouTube setelah video direkam dan diunggah]`
- **Pengumpulan Edlink:** `[Bagikan link video YouTube, link GitHub, ADR-002-refinement.pdf, dan Final-UML-diagram.pdf di Edlink]`

---

## 9. Checklist Validasi & Pengumpulan Minggu 2

- [x] Project Minggu 1 ditinjau tanpa dihapus (`docs/review-minggu-1.md`).
- [x] Class Diagram direvisi ke arsitektur Modular Monolith bebas *God Object* (maks 7 method, 0 siklus) dengan S-O-L-I-D penuh.
- [x] Use Case Diagram memiliki 5 aktor di luar boundary `Sevima Mini` serta `<<include>>` dan `<<extend>>` berarah benar.
- [x] Sequence PMB (7 *alt*, *sync* vs *async*, `UserFactory`) dan Sequence KRS (`loop`, maks 24 SKS, 6 *alt*, error kolektif, `NotificationService`) lengkap.
- [x] Seluruh diagram 100% sinkron (`docs/diagram-consistency.md`) dan berhasil dirender tanpa syntax error.
- [x] 7 prompt terbaik, AI Usage Log, OPAR, ADR-002 PDF, 7 screenshot *before–after*, dan Final UML PDF selesai.
- [x] Tidak ada implementasi kode backend/database Minggu 3–4 yang dikerjakan.
- [ ] Pasang Git, jalankan commit bertahap (Conventional Commits + tanda AI-assisted), dan push ke GitHub.
- [ ] Rekam video tutorial (layar, suara, kamera) mengikuti `video/video-script.md` dan unggah ke YouTube.
- [ ] Lengkapi link GitHub & YouTube pada Bagian 8 di atas dan kumpulkan link + PDF di Edlink.
