# Review Project dan Class Diagram Minggu 1 — Sevima Mini

**Acuan yang Diperiksa:** Proyek Minggu 1 pada `C:\Users\tyopu\Downloads\PBO-Minggu-01`  
**File Utama yang Diaudit:** `diagrams/class-diagram-final.mmd`, `docs/analisis-domain.md`, `docs/validasi-dan-revisi.md`, `docs/OPAR.md`, `docs/ADR-001-architecture-decisions.pdf`, `prompts/ai-usage-log.md`, `README.md`.

Dokumen ini menjadi dasar sebelum melakukan *refinement* desain, perancangan *Use Case Diagram*, *Sequence Diagram* PMB & KRS, serta penerapan SOLID penuh dan *design pattern* pada Minggu 2.

---

## 1. Inventaris Artefak Minggu 1 yang Ditemukan

Seluruh artefak Minggu 1 tersedia lengkap dan tidak dihapus (folder `PBO-Minggu-01` dipertahankan utuh, sedangkan deliverable Minggu 2 dibangun pada `PBO-Minggu-02` dengan tetap membawa salinan artefak fondasi Minggu 1):

- **Class Diagram Awal & Final:** `class-diagram.mmd` (output Prompt 1) dan `class-diagram-final.mmd` (14 class hasil 6 iterasi + revisi manual).
- **Analisis Domain & Audit:** `analisis-domain.md`, `validasi-dan-revisi.md`, `OPAR.md`, `ADR-001-architecture-decisions.pdf` (3 halaman).
- **Dokumentasi AI & Visual:** `prompts/ai-usage-log.md`, `screenshots/before-after/` (`before-prompt1.png`, `after-final.png`), `video/video-script.md`, `README.md`.
- **Status Git:** Belum ada repository `.git` lokal karena Git belum terpasang di mesin pengguna (sudah disiapkan `.gitignore` dan panduan commit bertahap).

---

## 2. Class yang Sudah Tersedia pada Minggu 1 (14 Class)

| Kategori | Class | Jml Atribut | Jml Method | Evaluasi Awal |
| :--- | :--- | :---: | :---: | :--- |
| **Hierarki User** | `User` *(abstract)* | 5 | 5 | Enkapsulasi kuat (`-password`, `#nama`, `#email`), polimorfisme `tampilkanDashboard()`. |
| **Hierarki User** | `Mahasiswa` | 4 | 5 | Ramping, belum mengimplementasi interface peran (ISP). |
| **Hierarki User** | `Dosen` | 2 | 5 | Ramping, perlu pemisahan peran persetujuan KRS & penilaian lewat interface (ISP). |
| **Hierarki User** | `Admin` | 2 | 5 | Masih memikul orkestrasi PMB (`verifikasiBerkas` & `konversiKeMahasiswa`) secara langsung. |
| **Hierarki User** | `CalonMahasiswa` | 3 | 5 | Ramping, perlu penyesuaian method `isiFormulir()` agar sinkron dengan skenario PMB. |
| **Entitas Inti** | `Course` | 4 | 5 | Sudah mendukung *self-association* prasyarat dan *composition* ke `Schedule`. |
| **Entitas Inti** | `Enrollment` | 4 | 7 | Memecah *many-to-many* `Mahasiswa`–`Course` secara searah. |
| **Entitas Inti** | `Schedule` | 5 | 2 | Fokus waktu, ruangan, dan `cekBentrok()`. |
| **Entitas Inti** | `Grade` | 4 | 3 | *Composition* `1` ke `0..1` pada `Enrollment` (sudah tepat). |
| **Entitas Inti** | `Payment` | 6 | 3 | Belum memiliki atribut/method denda keterlambatan untuk use case *extend* Bayar Denda. |
| **Pendukung** | `ProgramStudi` | 3 | 3 | *Aggregation* sahih ke `Dosen`, `Mahasiswa`, dan `Course`. |
| **Pendukung** | `Attendance` | 5 | 4 | Fondasi presensi QR Code. |
| **Service Awal** | `KRSValidator` | 1 | 4 | Semua 4 aturan validasi masih di-*hardcode* di dalam 1 class (belum OCP/Strategy). |
| **Service Awal** | `TranscriptService` | 0 | 3 | Masih menerima koleksi mentah, belum bergantung pada abstraksi `EnrollmentRepository` (DIP). |

---

## 3. Class & Abstraksi yang Masih Diperlukan untuk Minggu 2

Berdasarkan kebutuhan *Use Case Diagram*, *Sequence Diagram PMB*, *Sequence Diagram KRS*, prinsip SOLID lengkap (S, O, L, I, D), dan pola desain (*Factory, Observer, Strategy*), komponen berikut **belum ada di Minggu 1** dan harus ditambahkan:

1. **Orkestrasi & Layanan Modular (Mencegah God Object):**
   - `PMBService` — Mengorkestrasi pendaftaran calon mahasiswa, verifikasi admin, pembuatan mahasiswa via `UserFactory`, penyimpanan via `PMBRepository`, dan pengiriman notifikasi asinkron.
   - `KRSManager` — Menerima pengajuan KRS dari `Mahasiswa`, mendelegasikan validasi ke `KRSValidator`, menyimpan KRS berstatus `Pending Approval`, dan memicu notifikasi ke Dosen PA.
   - `ScheduleService` — Menyediakan layanan pengecekan jadwal bentrok lintas mata kuliah untuk `KRSValidator` serta jadwal kuliah mahasiswa.
2. **Abstraksi Persistence / Repository (Dependency Inversion Principle):**
   - `PMBRepository` (`<<interface>>`) — Kontrak penyimpanan & pencarian data `CalonMahasiswa` dan `Mahasiswa`.
   - `CourseRepository` (`<<interface>>`) — Kontrak pencarian mata kuliah, prasyarat, dan jadwal kelas.
   - `EnrollmentRepository` (`<<interface>>`) — Kontrak pembacaan riwayat nilai lulus, KRS aktif, dan penyimpanan `Enrollment`.
3. **Design Patterns (Factory, Observer, Strategy):**
   - `UserFactory` *(Factory Pattern)* — Memusatkan logika pembuatan objek `Mahasiswa` (termasuk generate NIM berformat tahun + kode prodi + nomor urut) dan user lain.
   - `ValidationRule` (`<<interface>>`) + 4 strategi konkret (`PrerequisiteValidationRule`, `CreditLimitValidationRule`, `ScheduleConflictValidationRule`, `DuplicateEnrollmentValidationRule`) + `ValidationResult` *(Strategy Pattern + OCP)* — Memungkinkan penambahan aturan validasi baru (misal cek tunggakan SPP) tanpa mengubah `KRSValidator` maupun `KRSManager`, serta mengumpulkan seluruh error validasi sekaligus.
   - `EventListener` (`<<interface>>`), `NotificationChannel` (`<<interface>>`), `EmailNotificationChannel`, dan `NotificationService` *(Observer Pattern + DIP)* — Memisahkan pengiriman notifikasi asinkron (akun PMB, KRS pending approval, perubahan status) agar service utama tidak bergantung pada detail email/WhatsApp.
4. **Interface Kecil Sesuai Peran (Interface Segregation Principle):**
   - `IPengisiKRS` (diimplementasikan `Mahasiswa`), `IPenyetujuKRS` dan `IPenilai` (diimplementasikan `Dosen`).

---

## 4. Audit Masalah Desain Minggu 1

### A. Potensi God Object & Jumlah Method
- **Status Minggu 1:** Tidak ditemukan *God Object* maupun class dengan ≥ 20 method (tertinggi 7 method di `Enrollment`).
- **Risiko Jika Masuk Skenario Minggu 2 Tanpa Refinement:** Jika alur PMB (pendaftaran, verifikasi, pembuatan NIM, kirim email) tetap ditaruh di `Admin`, maka `Admin` akan membengkak dan melanggar SRP. Demikian pula jika alur submit KRS, penyimpanan, dan notifikasi tidak dipisahkan ke `KRSManager` dan `NotificationService`, risiko lahirnya *God Object* seperti `SistemAkademik` sangat tinggi.

### B. Relasi yang Perlu Disesuaikan
- `Admin ..> Mahasiswa : menerbitkan NIM` dan `Admin.konversiKeMahasiswa()` di Minggu 1 terlalu menggabungkan peran aktor `Admin` dengan logika pembuatan objek + generator NIM. Pada Minggu 2, tanggung jawab pembuatan `Mahasiswa` + NIM dipindahkan ke `UserFactory` yang dipanggil oleh `PMBService`.
- `KRSValidator` di Minggu 1 langsung bergantung pada parameter daftar objek mentah tanpa lapisan `CourseRepository`, `EnrollmentRepository`, dan `ScheduleService`, sehingga belum sesuai dengan alur *Sequence Diagram KRS*.
- `Payment` belum mendukung perhitungan denda keterlambatan padahal di *Use Case Diagram* terdapat relasi `Bayar Denda <<extend>> Melakukan Pembayaran SPP`.

### C. Circular Dependency
- **Status Minggu 1:** Sudah **0 circular dependency** (DAG terverifikasi).
- **Target Minggu 2:** Kondisi bebas siklus wajib dipertahankan setelah penambahan service, repository, factory, strategy, dan observer.

### D. Evaluasi Pelanggaran & Kesenjangan Prinsip SOLID pada Minggu 1

| Prinsip SOLID | Kondisi pada Desain Minggu 1 | Rencana Perbaikan di Minggu 2 |
| :--- | :--- | :--- |
| **S — Single Responsibility** | Cukup baik pada entitas, tetapi `Admin` masih merangkap verifikasi berkas, manajemen course, dan pembuatan objek `Mahasiswa` beserta NIM. | Pisahkan alur PMB ke `PMBService`, pembuatan objek+NIM ke `UserFactory`, orkestrasi KRS ke `KRSManager`, jadwal ke `ScheduleService`, dan notifikasi ke `NotificationService`. |
| **O — Open/Closed** | **Belum terpenuhi:** `KRSValidator` me-*hardcode* 4 method validasi; menambah aturan baru (misal cek tunggakan SPP) memaksa modifikasi class `KRSValidator`. | Terapkan **Strategy Pattern** dengan interface `ValidationRule` dan 4 kelas aturan terpisah sehingga aturan baru cukup didaftarkan tanpa mengubah `KRSValidator`/`KRSManager`. |
| **L — Liskov Substitution** | **Sudah baik:** `User` abstrak tanpa method khusus `Mahasiswa` (seperti `hitungIPK`), seluruh turunan konsisten pada `login`, `logout`, `tampilkanDashboard`. | Pertahankan ketat; pastikan tidak ada method spesifik peran yang bocor ke `User`. |
| **I — Interface Segregation** | **Belum dimodelkan:** Belum ada segregasi interface kemampuan antarperan akademik. | Tambahkan interface kecil terpisah (`IPengisiKRS`, `IPenyetujuKRS`, `IPenilai`) alih-alih satu interface besar `AktivitasAkademik`. |
| **D — Dependency Inversion** | **Belum terpenuhi:** Service belum bergantung pada abstraksi repository maupun saluran notifikasi (`NotificationChannel`). | Definisikan abstraksi `PMBRepository`, `CourseRepository`, `EnrollmentRepository`, `ValidationRule`, `EventListener`, dan `NotificationChannel` dengan *dependency injection*. |

---

## 5. Kesimpulan Tinjauan Awal

Fondasi entitas Minggu 1 (`User` + 4 subclass, `Course`, `Enrollment`, `Schedule`, `Grade`, `Payment`, `ProgramStudi`, `Attendance`) sudah kuat dan bebas *circular dependency*, sehingga **dipertahankan**. Refinement Minggu 2 difokuskan pada penambahan lapisan *service*, *repository*, *design pattern* (*Factory, Observer, Strategy*), dan prinsip OCP/ISP/DIP agar seluruh 4 diagram (`class-diagram.mmd`, `usecase-diagram.mmd`, `sequence-pmb.mmd`, `sequence-krs.mmd`) saling sinkron dan siap masuk tahap implementasi PMB pada Minggu 3–4.
