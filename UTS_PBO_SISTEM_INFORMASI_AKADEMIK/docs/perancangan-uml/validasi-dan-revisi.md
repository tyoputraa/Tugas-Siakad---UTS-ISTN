# Validasi Desain SOLID, Refactor God Object, dan Revisi Manual (Minggu 2)

Dokumen ini merangkum audit prinsip **SOLID**, penghindaran **God Object**, verifikasi *design patterns*, serta seluruh perbedaan nyata antara hasil mentah AI dan revisi manual pada keempat diagram Minggu 2.

---

## 1. Audit 5 Prinsip SOLID pada Class Diagram Final (`diagrams/class-diagram.mmd`)

| Prinsip | Implementasi Nyata pada Desain Final | Bukti Class / Relasi |
| :--- | :--- | :--- |
| **S — Single Responsibility Principle (SRP)** | Setiap class memiliki tepat satu tanggung jawab utama dan satu alasan untuk berubah. Tidak ada class raksasa `SistemAkademik`. Duplikasi `hitungIPK()` di `Mahasiswa` (yang sempat muncul kembali di output AI Prompt 5) telah dihapus agar perhitungan IPK terpusat di `TranscriptService`. | `PMBService` (alur PMB), `KRSManager` (orkestrasi KRS), `KRSValidator` (eksekusi aturan KRS), `ScheduleService` (cek bentrok & jadwal), `TranscriptService` (IPS/IPK/transkrip), `NotificationService` (notifikasi), `UserFactory` (instansiasi user & NIM). |
| **O — Open/Closed Principle (OCP)** | Sistem validasi KRS terbuka untuk perluasan aturan baru (misal aturan cek tunggakan SPP di masa depan) tanpa memodifikasi `KRSValidator` maupun `KRSManager`. Demikian pula penambahan pendengar event baru (misal *AuditLogListener*) cukup mengimplementasikan `EventListener`. | `ValidationRule <<interface>>` dengan 4 implementasi (`PrerequisiteValidationRule`, `CreditLimitValidationRule`, `ScheduleConflictValidationRule`, `DuplicateEnrollmentValidationRule`) dan `KRSValidator.tambahRule(rule)`. |
| **L — Liskov Substitution Principle (LSP)** | Seluruh turunan `User` (`Mahasiswa`, `Dosen`, `Admin`, `CalonMahasiswa`) dapat menggantikan `User` secara konsisten pada `login()`, `logout()`, `updatePassword()`, `tampilkanDashboard()`, dan `getRole()`. Tidak ada method khusus peran (seperti `hitungIPK`) di kelas induk `User`. | `User <<abstract>>` ← `Mahasiswa`, `Dosen`, `Admin`, `CalonMahasiswa`. |
| **I — Interface Segregation Principle (ISP)** | Tidak ada satu interface raksasa (seperti `AktivitasAkademik`) yang memaksa `Mahasiswa` memiliki `inputNilai()`. Interface dipecah kecil sesuai peran dan satu class dapat mengimplementasikan lebih dari satu interface kecil bila memang menjadi perannya. | `IPengisiKRS` (`Mahasiswa`), `IPenyetujuKRS` & `IPenilai` (`Dosen`). |
| **D — Dependency Inversion Principle (DIP)** | Service tingkat tinggi tidak bergantung pada detail penyimpanan database atau detail protokol email (SMTP/WhatsApp), melainkan bergantung pada abstraksi interface yang disuntikkan (*dependency injection*). | `PMBService` → `PMBRepository` & `EventListener`; `KRSManager` → `EnrollmentRepository` & `EventListener`; `NotificationService` → `NotificationChannel` (`EmailNotificationChannel`); `ValidationRule` → `CourseRepository` & `EnrollmentRepository`. |

---

## 2. Audit Anti-God Object & Pemeriksaan Circular Dependency

- **Temuan God Object pada Output AI Awal (Prompt 3):** Ketika diminta membuat Sequence Diagram KRS dari 6 langkah PDF, AI menghasilkan satu partisipan tunggal bernama `Sistem` yang merangkap submit KRS, cek prasyarat, cek 24 SKS, cek jadwal bentrok, update status, hingga kirim notifikasi. Desain ini dipecah tuntas menjadi `KRSManager`, `KRSValidator`, `CourseRepository`, `EnrollmentRepository`, `ScheduleService`, dan `NotificationService`.
- **Distribusi Jumlah Method pada `class-diagram.mmd` Final (34 Class & Interface):**
  - Jumlah method tertinggi per class: **7 method** (`Enrollment`), diikuti `Dosen` (6 method) dan `Mahasiswa` (6 method).
  - Seluruh service memiliki **2 hingga 5 method** (`PMBService`: 5, `KRSManager`: 3, `KRSValidator`: 3, `ScheduleService`: 2, `TranscriptService`: 3, `NotificationService`: 4).
  - **0 class dengan 20+ method** (aman penuh dari *God Object*).
- **Pemeriksaan Circular Dependency:** Hasil penelusuran DFS otomatis (`validate_m2.py`) terhadap seluruh 69 relasi pada `class-diagram.mmd` menghasilkan **`Directed cycles found: []` (0 circular dependency)**. Relasi `Course "0..*" --> "0..*" Course : prasyarat` merupakan *self-association* yang valid secara domain.

---

## 3. Rincian Perbandingan Before–After & Revisi Manual per Diagram

### A. Use Case Diagram (`diagrams/usecase-diagram.mmd`)
- **Output AI (Prompt 1):** Sudah memisahkan aktor di luar boundary `Sevima Mini`, memiliki 4 `<<include>>` pada `Mengisi KRS` dan 2 `<<extend>>` (`Ajukan Revisi KRS`, `Bayar Denda Keterlambatan`).
- **Kekurangan Nyata yang Ditemukan & Direvisi Manual:**
  1. `Calon Mahasiswa` terhubung ke 3 oval terpisah (`Mendaftar`, `Isi Formulir`, `Unggah Berkas`) tanpa relasi `<<include>>`, padahal isi formulir dan unggah berkas adalah bagian wajib pendaftaran → ditambahkan `Mendaftar Calon Mahasiswa -. "«include»" .-> Mengisi Formulir PMB` dan `Mengunggah Berkas PMB`.
  2. Aktor `Sistem PMB` hanya terhubung ke 1 use case (`Membuat Data Mahasiswa Baru & NIM`) → diperluas ke pendaftaran dan verifikasi berkas PMB sebagai aktor sistem sekunder di sisi kanan boundary.
  3. Penjelasan AI untuk `Ajukan Revisi KRS <<extend>> Approve KRS` keliru menyebut kondisi "setelah disetujui" → diluruskan sesuai materi dosen menjadi kondisional ketika Dosen PA menolak/meminta perbaikan KRS.
  4. Belum ada use case `Menolak Pendaftaran PMB` (temuan Prompt 7 — tidak simetris dengan cabang `tolakPendaftaran` pada Sequence PMB dan `Menolak KRS`) → ditambahkan dan dihubungkan ke `Admin Akademik`.
  5. Styling visual aktor vs use case utama vs use case `<<include>>` vs `<<extend>>` ditingkatkan agar mudah dibaca pada render final.

### B. Sequence Diagram PMB (`diagrams/sequence-pmb.mmd`)
- **Before (Output AI Prompt 2 — tersimpan di `screenshots/before-after/sequence-pmb-before.png`):** Hanya *happy path* tanpa satu pun fragmen `alt`; notifikasi email dikirim secara *synchronous* (`->>+`) sehingga `PMBService` menunggu email terkirim sebelum membalas `Admin`; belum menampilkan `generateNIM()` maupun pengecekan berkas.
- **Iterasi (Output AI Prompt 4) & Revisi Manual Pasca-Prompt 7:**
  1. Menambahkan 7 cabang `alt` spesifik: formulir tidak lengkap, data tidak valid, gagal simpan calon, berkas tidak lengkap, ditolak admin, gagal buat objek `Mahasiswa`, gagal simpan `Mahasiswa`, dan email gagal terkirim.
  2. Mengubah pengiriman notifikasi ke **asynchronous (`-)`)** via `onEvent("PMB_APPROVED", payload)` dan memindahkan blok aktivasi `NotificationService` ke **setelah** `deactivate PMBRepository` & `deactivate PMBService` sehingga kegagalan pengiriman email benar-benar terisolasi (*log error & retry*) dan tidak membatalkan pembuatan mahasiswa.
  3. Menyelaraskan seluruh nama method terhadap Class Diagram: menghapus method tak terdaftar (`periksaBerkas`, `tandaiBerkasTidakLengkap`), mengganti `updateStatus` → `updateStatusSeleksi`, menyamakan parameter `data` → `calon`, dan memastikan seluruh `activate`/`deactivate` seimbang 100%.

### C. Sequence Diagram Validasi KRS (`diagrams/sequence-krs.mmd`)
- **Before (Output AI Prompt 3 — tersimpan di `screenshots/before-after/sequence-krs-before.png`):** Seluruh logika ditumpuk di satu partisipan *God Object* bernama `Sistem`; tidak ada `loop`, tidak ada `self-call` hitung SKS, hanya satu cabang generik `Gagal Validasi`, dan notifikasi ke Dosen PA bersifat *synchronous*.
- **Iterasi (Output AI Prompt 4) & Revisi Manual Pasca-Prompt 7:**
  1. Memecah `Sistem` menjadi 6 kolaborator modular (`KRSManager`, `KRSValidator`, `CourseRepository`, `EnrollmentRepository`, `ScheduleService`, `NotificationService`) + aktor `Mahasiswa` & `DosenPA (Dosen)`.
  2. Menambahkan `loop` pemeriksaan tiap mata kuliah, *self-call* `hitungTotalSKS`, 6 *alternate flow* spesifik (prasyarat belum lulus, batas > 24 SKS, jadwal bentrok, double enrollment, gagal simpan KRS, dan semua valid), serta pengumpulan semua error sekaligus ke dalam 1 objek `ValidationResult`.
  3. Memperbaiki temuan sinkronisasi Prompt 7: menambahkan argumen `mahasiswa` pada `submitKRS(mahasiswa, daftarCourse, semester)`, menambahkan pemanggilan `CourseRepository.getJadwalByCourse(course.kodeMK)` dan `ScheduleService.getJadwalMahasiswa()`, menyamakan parameter ke `course.kodeMK` & `mahasiswa.nim`, memanggil `KRSManager.simpanKRSPending(...)` sebelum `EnrollmentRepository.simpanEnrollment(enrollment)` (1 argumen), serta memindahkan blok *async* `NotificationService.kirimNotifikasiKRSPending(...)` ke setelah `deactivate EnrollmentRepository` & `deactivate KRSManager`.

### D. Class Diagram Refinement (`diagrams/class-diagram.mmd`)
- **Before (Minggu 1 — `class-diagram-minggu-1.mmd`):** 14 class tanpa `PMBService`, `KRSManager`, `ScheduleService`, `UserFactory`, `NotificationService`, *Repository interfaces*, *Strategy* `ValidationRule`, maupun interface ISP.
- **Regresi Nyata pada Output AI Prompt 5 (yang bahkan terlewat oleh audit AI sendiri di Prompt 6!) & Revisi Manual:**
  1. **Regresi 1:** Output Prompt 5 menghilangkan relasi pewarisan `User <|-- CalonMahasiswa` dan menaruh atribut duplikat `namaLengkap`/`email` di `CalonMahasiswa` → **dipulihkan secara manual** (`User <|-- CalonMahasiswa`).
  2. **Regresi 2:** Output Prompt 5 menghilangkan *self-association* `Course "0..*" --> "0..*" Course : prasyarat` dan *aggregation* `ProgramStudi "0..1" o-- "1..*" Dosen` → **dipulihkan secara manual**.
  3. **Regresi 3:** Output Prompt 5 mengembalikan `Mahasiswa "1" *-- "*" Payment` ke *composition* dan menaruh `Mahasiswa.hitungIPK()` (duplikasi dengan `TranscriptService`) → **dikembalikan ke association searah `Payment "0..*" --> "1" Mahasiswa` dan `hitungIPK()` dihapus dari `Mahasiswa`**.
  4. **Regresi 4:** Output Prompt 5 menghapus `-username`, `+updatePassword()`, dan mengubah `#nama`/`#email` di `User` kembali ke `private (-)` serta menghilangkan `qrToken` pada `Attendance` → **dipulihkan secara manual**.
  5. **Integrasi Temuan Valid Prompt 6 & 7:** Menambahkan parameter `semester String` ke `KRSManager.submitKRS`, `KRSValidator.validasiKRS`, dan `ValidationRule.validate`; menambahkan `-batasBayar Date` pada `Payment`; mengubah `EventListener.onEvent` menjadi `Map~String, String~`; serta melengkapi helper internal `-validasiFormulirDanData`, `-hitungTotalSKS`, dan `-logErrorDanAntrekanRetry` agar cocok 1-ke-1 dengan kedua Sequence Diagram.
