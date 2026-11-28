# Validasi Desain dan Revisi Manual — Sevima Mini (Minggu 1)

Dokumen ini mencatat hasil audit desain Class Diagram secara menyeluruh terhadap hasil AI (dari **Prompt 1** hingga **Prompt 6**) serta daftar perubahan manual yang diterapkan untuk menghasilkan [`diagrams/class-diagram-final.mmd`](../diagrams/class-diagram-final.mmd).

Seluruh temuan yang tertulis di bawah ini adalah **kesalahan dan kekurangan yang benar-benar ditemukan** pada output AI selama proses pengerjaan.

---

## 1. Checklist Audit Desain Class Diagram Final

| No | Kriteria Audit | Status | Hasil Verifikasi pada Diagram Final |
| :-: | :--- | :---: | :--- |
| 1 | Apakah *inheritance* masuk akal (uji *is-a*)? | **Lulus** | `Mahasiswa`, `Dosen`, `Admin`, dan `CalonMahasiswa` seluruhnya adalah `User` (`<<abstract>>`). Tidak ada pewarisan yang dipaksakan di luar hierarki `User`. |
| 2 | Apakah semua class memiliki tanggung jawab yang jelas (SRP)? | **Lulus** | Setiap class memiliki satu tanggung jawab utama; validasi KRS dipisahkan ke `KRSValidator` dan kalkulasi IPS/IPK + transkrip dipisahkan ke `TranscriptService`. |
| 3 | Apakah relasi *many-to-many* sudah menggunakan `Enrollment`? | **Lulus** | `Mahasiswa` dan `Course` tidak terhubung langsung, melainkan dijembatani oleh `Enrollment` (`Enrollment "0..*" --> "1" Mahasiswa` dan `Enrollment "0..*" --> "1" Course`). |
| 4 | Apakah `Grade` terhubung ke `Enrollment`? | **Lulus** | `Enrollment "1" *-- "0..1" Grade` (bukan langsung ke `Mahasiswa`), karena nilai melekat pada satu mata kuliah dan satu semester tertentu. |
| 5 | Apakah *composition* dan *aggregation* digunakan dengan benar? | **Lulus** | *Composition* hanya pada `Course *-- Schedule` dan `Enrollment *-- Grade`. *Aggregation* hanya pada `ProgramStudi o-- Dosen`, `ProgramStudi o-- Mahasiswa`, dan `ProgramStudi o-- Course`. |
| 6 | Apakah *multiplicity* sudah sesuai? | **Lulus** | Seluruh relasi asosiasi, agregasi, komposisi, dan konversi PMB mencantumkan kardinalitas eksplisit (`1`, `0..1`, `1..*`, `0..*`). |
| 7 | Apakah semua atribut dan method memiliki *visibility modifier*? | **Lulus** | Seluruh atribut dan method pada ke-14 class memakai `+`, `-`, atau `#`; `password` dan `ipk` bersifat `private (-)`. |
| 8 | Apakah ada *circular dependency*? | **Lulus** | **Tidak ada.** Seluruh graf dependensi & asosiasi antarclass berbentuk *Directed Acyclic Graph* (DAG) terverifikasi (kecuali *self-association* prasyarat `Course --> Course` yang memang disyaratkan domain). |
| 9 | Apakah ada *God Object* (≥ 20 method)? | **Lulus** | **Tidak ada.** Jumlah method tertinggi per class adalah **7 method** (`Enrollment`), sedangkan `Mahasiswa` hanya memiliki 5 method. |
| 10 | Apakah syntax Mermaid berhasil dirender? | **Terverifikasi** | Diuji menggunakan renderer Mermaid lokal pada tahap validasi akhir (lihat bagian bukti render pada README & `screenshots/before-after/`). |
| 11 | Apakah ada class yang tidak dibutuhkan? | **Lulus** | Seluruh 14 class memiliki peran nyata dalam 6 modul Sevima Mini atau pemenuhan SRP; 3 interface kosong (`IAuthenticatable`, `IPrerequisiteChecker`, `IGradeCalculator`) dari Prompt 1 telah dihapus. |

---

## 2. Perbandingan Ringkas: Hasil AI Awal (Prompt 1) vs Iterasi Akhir (Prompt 6) vs Revisi Manual Final

| Aspek Desain | Output AI Awal (`class-diagram.mmd` — Prompt 1) | Output AI Iterasi ke-6 (Prompt 6) | Final Revisi Manual (`class-diagram-final.mmd`) |
| :--- | :--- | :--- | :--- |
| **Jumlah Class/Interface** | 9 class + 3 interface menggantung (12 total) | 14 class (tanpa interface kosong) | 14 class (ramping, tanpa interface kosong) |
| **Class `Payment`, `ProgramStudi`, `Attendance`** | Tidak ada | Lengkap | Lengkap & getter/parameter disempurnakan |
| **Atribut `User`** | `-id`, `-nama`, `-email` (**`username` & `password` hilang**) | `-userId`, `-username`, `-password`, `#nama`, `#email` | Sama, terenkapsulasi penuh |
| **Atribut `Enrollment`** | `tanggalDaftar`, `status` (**`semester` & `tahunAkademik` hilang**) | `enrollmentId`, `semester`, `tahunAkademik`, `status` | Sama + getter `getCourse()`, `getSemester()` |
| **Atribut `Schedule`** | `-jam String` tunggal (tidak bisa cek bentrok) | `-jamMulai Time`, `-jamSelesai Time` | Sama + konsistensi nama `getInfoJadwal()` |
| **Relasi `Enrollment` & Prasyarat `Course`** | Salah pakai *aggregation* (`o--`) pada `Enrollment`, prasyarat `Course`, dan `Dosen o-- Course` | Diperbaiki ke *association* searah (`-->`) | Dipertahankan + dipertegas komentar semantik |
| **Relasi `Payment`** | Tidak ada (pada Prompt 2 salah pakai *composition* `*--`) | Association searah `Payment "0..*" --> "1" Mahasiswa` | Sama + parameter `nominal` pada `prosesPembayaran()` |
| **Circular Dependency** | Tidak lengkap namun berisiko saat `Dosen` masuk KRS (pada Prompt 3–4 muncul siklus `Course -> Schedule -> Dosen -> Enrollment <-> Course`) | Siklus diputus lewat asosiasi searah dan pembalikan `Dosen --> Schedule` | Terverifikasi 100% DAG bebas siklus termasuk `Admin ..> Mahasiswa` |
| **Kepatuhan SRP / Anti God Object** | Validasi ditaruh di `Enrollment` dengan interface kosong; `Mahasiswa` tanpa pemisahan transkrip | `KRSValidator` & `TranscriptService` dipisahkan | Disempurnakan dengan getter yang dibutuhkan validator/service agar dapat diimplementasikan tanpa melanggar enkapsulasi |

---

## 3. Rincian Setiap Revisi (Selama Iterasi & Revisi Manual Akhir)

### Revisi 1 — Penambahan Class Inti `Payment`, `ProgramStudi`, dan `Attendance`
- **Kesalahan / Kekurangan Hasil AI (Prompt 1):** Class `Payment` (wajib dalam spesifikasi 5 class inti) tidak dihasilkan sama sekali; entitas `ProgramStudi` (untuk agregasi) dan `Attendance` (fondasi presensi QR) juga belum tersedia.
- **Perubahan yang Dilakukan:** Menambahkan class `Payment`, `ProgramStudi`, dan `Attendance` lengkap dengan atribut serta method inti pada Prompt 2.
- **Alasan Perubahan:** Tanpa `Payment`, modul keuangan SPP tidak memiliki representasi struktur; tanpa `ProgramStudi`, tidak ada relasi *aggregation* yang secara domain benar-benar lemah; tanpa `Attendance`, modul ke-6 (Presensi QR) tidak terwakili.
- **Prinsip OOP / UML yang Mendasari:** *Domain Completeness* & pemetaan kebutuhan bisnis ke class diagram UML.

### Revisi 2 — Penghapusan 3 Interface Menggantung (`IAuthenticatable`, `IPrerequisiteChecker`, `IGradeCalculator`)
- **Kesalahan / Kekurangan Hasil AI (Prompt 1):** AI secara spontan menambahkan tiga interface yang tidak diminta dan tidak memiliki kelas implementasi konkret (`IPrerequisiteChecker` dan `IGradeCalculator` menggantung tanpa implementor).
- **Perubahan yang Dilakukan:** Menghapus ketiga interface tersebut pada Prompt 2 dan menggantikan kebutuhan validasi/perhitungan dengan class konkret `KRSValidator` dan `TranscriptService` pada Prompt 6.
- **Alasan Perubahan:** Interface tanpa implementor menambah kompleksitas semu (*over-engineering*) dan tidak sesuai aturan Minggu 1 agar tidak menambahkan struktur yang tidak dibutuhkan.
- **Prinsip OOP / UML yang Mendasari:** *KISS (Keep It Simple)* & *Abstraction* yang proporsional terhadap kebutuhan domain.

### Revisi 3 — Penambahan Atribut Kritis yang Hilang (`username`, `password`, `semester`, `tahunAkademik`, `jamMulai`, `jamSelesai`)
- **Kesalahan / Kekurangan Hasil AI (Prompt 1):** `User` tidak punya `username` dan `password`; `Enrollment` memakai `tanggalDaftar` alih-alih `semester` dan `tahunAkademik`; `Schedule` hanya memakai satu atribut `jam String`.
- **Perubahan yang Dilakukan:** Menambahkan `-username`, `-password` pada `User`, mengganti `tanggalDaftar` menjadi `-semester` dan `-tahunAkademik` pada `Enrollment`, serta memecah `jam` menjadi `-jamMulai Time` dan `-jamSelesai Time` pada `Schedule`.
- **Alasan Perubahan:** Autentikasi mustahil berjalan tanpa `username`/`password`; KRS dan transkrip bergantung pada semester & tahun akademik; deteksi jadwal bentrok memerlukan rentang waktu mulai dan selesai.
- **Prinsip OOP / UML yang Mendasari:** *Encapsulation* & *Data Integrity*.

### Revisi 4 — Koreksi Semantik Relasi *Aggregation*, *Composition*, dan *Association*
- **Kesalahan / Kekurangan Hasil AI (Prompt 1 & Prompt 2):**
  1. AI menggunakan *aggregation* (`o--`) untuk `Mahasiswa o-- Enrollment`, `Course o-- Enrollment`, `Course o-- Course : prasyarat`, dan `Dosen o-- Course`.
  2. Pada Prompt 2, AI menggunakan *composition* (`*--`) untuk `Mahasiswa *-- Payment` dan `Schedule *-- Attendance`.
- **Perubahan yang Dilakukan:**
  1. Mengubah `Enrollment`, `Payment`, `Attendance`, dan `prasyarat` menjadi **Association** (`--` / `-->`).
  2. Mengubah relasi dosen menjadi `Dosen "1" --> "0..*" Schedule : mengampu`.
  3. Mempertahankan *Composition* hanya pada `Course *-- Schedule` dan `Enrollment *-- Grade`.
  4. Menerapkan *Aggregation* secara tepat pada `ProgramStudi o-- Dosen`, `ProgramStudi o-- Mahasiswa`, dan `ProgramStudi o-- Course`.
- **Alasan Perubahan:** Prasyarat bukan hubungan *whole-part*; `Payment` adalah catatan audit keuangan yang tidak boleh otomatis ikut hilang saat objek mahasiswa dinonaktifkan; `Dosen` mengampu jadwal kelas tertentu, bukan "memiliki" mata kuliah. Sebaliknya, jika `ProgramStudi` ditutup, `Dosen` tetap hidup dan dapat pindah prodi (*aggregation* sejati).
- **Prinsip OOP / UML yang Mendasari:** Semantik relasi UML (*whole-part lifecycle test*: apakah bagian ikut mati jika wadah dihapus?).

### Revisi 5 — Pengetatan *Encapsulation* dan Konsistensi Tipe Data
- **Kesalahan / Kekurangan Hasil AI (Prompt 1–3):** `nama` dan `email` pada `User` bersifat `private (-)` sehingga menyulitkan akses subclass; tipe bilangan desimal tercampur antara `float` (`ipk`, `nilaiAngka`, `bobot`) dan `double` (`Payment.jumlah`); `User` belum punya `updatePassword()`; `Mahasiswa` belum punya `getIpk()`/`updateIpk()`.
- **Perubahan yang Dilakukan:** Mengubah `nama` dan `email` pada `User` menjadi `protected (#)`, menjaga `userId`, `username`, `password`, dan `ipk` tetap `private (-)`, menyamakan seluruh bilangan desimal ke `double`, serta melengkapi method akses terkendali pada Prompt 4.
- **Alasan Perubahan:** Menerapkan prinsip penyembunyian data sensitif sembari memberi akses terkontrol ke subclass (`protected`) dan kelas luar (`public` getter/updater).
- **Prinsip OOP / UML yang Mendasari:** *Encapsulation* dan *Inheritance*.

### Revisi 6 — Eliminasi *Circular Dependency* dan Pemisahan SRP (`KRSValidator` & `TranscriptService`)
- **Kesalahan / Kekurangan Hasil AI (Prompt 2–4):**
  1. Terbentuk siklus ketergantungan nyata: `Course -> Schedule -> Dosen -> Enrollment <-> Course`, serta potensi siklus melalui `Course -> ProgramStudi -> Dosen -> Enrollment -> Course`.
  2. Logika validasi KRS tersebar pada `Mahasiswa.hitungTotalSKS()` dan `Enrollment.validasiPrasyarat()`.
  3. `Schedule` memiliki `generateQRToken()` yang mencampurkan tanggung jawab penjadwalan dengan modul Presensi QR.
- **Perubahan yang Dilakukan:**
  1. Memisahkan validasi KRS ke `KRSValidator` dan perhitungan IPS/IPK + transkrip ke `TranscriptService` (Prompt 6).
  2. Memindahkan `generateQRToken()` ke `Attendance`.
  3. Membalik arah `Schedule --> Dosen` menjadi `Dosen "1" --> "0..*" Schedule`, mengubah asosiasi transaksi menjadi searah (`Enrollment --> Mahasiswa`, `Enrollment --> Course`, `Payment --> Mahasiswa`), dan mengganti `Course --> ProgramStudi` menjadi `ProgramStudi o-- Course`.
- **Alasan Perubahan:** Mencegah `Mahasiswa` berkembang menjadi *God Object*, menjaga tiap class hanya punya satu alasan untuk berubah, serta memastikan seluruh modul dapat dikompilasi dan diuji secara terpisah tanpa ketergantungan melingkar.
- **Prinsip OOP / UML yang Mendasari:** *Single Responsibility Principle (SRP)* dan *Acyclic Dependencies Principle (ADP)*.

### Revisi 7 — Penyempurnaan Manual Pasca-Prompt 6 (Audit Akhir Menuju `class-diagram-final.mmd`)
Setelah output AI pada Prompt 6 selesai, dilakukan **revisi manual langsung** terhadap 6 temuan detail yang masih tersisa:

| No | Temuan Nyata pada Output AI Prompt 6 | Revisi Manual pada `class-diagram-final.mmd` | Alasan & Prinsip OOP/UML |
| :-: | :--- | :--- | :--- |
| 7.1 | `Admin` memiliki `-adminId String` yang redundan dengan `-userId String` warisan `User`. | Mengubah `-adminId` menjadi `-kodeAdmin String`, dan menyelaraskan `Dosen.-departemen` menjadi `-bidangKeahlian`, `CalonMahasiswa.-noPendaftaran` menjadi `-nomorPendaftaran`, serta `Course.-kode`/`-nama` menjadi `-kodeMK`/`-namaMK`. | Menghindari ambiguitas atribut warisan dan menjaga konsistensi penamaan domain (*Clean Naming & Inheritance*). |
| 7.2 | `Course` dan `Enrollment` memiliki atribut `private` tanpa getter yang diperlukan `KRSValidator` dan `TranscriptService`. | Menambahkan `+getKodeMK()`, `+getSks()`, `+getPrasyarat()` pada `Course`; menambahkan `+getCourse()`, `+getSemester()` pada `Enrollment`; menambahkan `+getStatusKehadiran()` pada `Attendance`. | Agar `KRSValidator` dan `TranscriptService` benar-benar dapat mengakses data tanpa merusak *Encapsulation* (tidak mengubah atribut jadi `public`). |
| 7.3 | `Payment.prosesPembayaran()` tidak memiliki parameter jumlah bayar. | Memperbarui signature menjadi `+prosesPembayaran(nominal double) boolean`. | Memastikan kontrak method mencerminkan kebutuhan transaksi sebenarnya (*Contract Clarity*). |
| 7.4 | `ProgramStudi` hanya memiliki `getInfoProdi()` tanpa method pengelolaan anggota agregasi. | Menambahkan `+tambahDosen(dosen Dosen) void` dan `+tambahMahasiswa(mahasiswa Mahasiswa) void`. | Menyelaraskan perilaku class dengan relasi *Aggregation* `ProgramStudi o-- Dosen` dan `ProgramStudi o-- Mahasiswa`. |
| 7.5 | `Admin.konversiKeMahasiswa(...)` menghasilkan `Mahasiswa`, tetapi relasi ketergantungan `Admin ..> Mahasiswa` belum tergambar di diagram. | Menambahkan relasi `Admin ..> Mahasiswa : menerbitkan NIM` (sudah diverifikasi tetap bebas siklus karena `Admin` ber-in-degree 0). | Konsistensi antara signature method dan garis relasi UML (*Model Consistency*). |
| 7.6 | `Dosen.beriNilai(...)` dan `Dosen.tolakEnrollment(enrollment)` kurang seragam dengan kebutuhan alasan penolakan & istilah domain; `CalonMahasiswa.daftarUlang()` ambigu dengan peran mahasiswa baru. | Menyelaraskan menjadi `+inputNilai(enrollment Enrollment, nilaiAngka double) Grade`, `+tolakEnrollment(enrollment Enrollment, alasan String) void`, dan menghapus `daftarUlang()` dari `CalonMahasiswa`. | Kejelasan batas tanggung jawab antar peran (*SRP & Domain Fidelity*). |

---

## 4. Verifikasi Bebas *Circular Dependency* (Analisis Graf DAG)

Berikut ringkasan arah ketergantungan pada [`class-diagram-final.mmd`](../diagrams/class-diagram-final.mmd) yang membuktikan tidak adanya siklus antarclass:

1. **Lapisan Service & Aktor Penggerak (`in-degree = 0` pada relasi asosiasi/dependensi):** `Admin`, `KRSValidator`, `TranscriptService`, `Payment`, `Attendance`.
2. **Lapisan Transisi & Organisasi:** `CalonMahasiswa` (dituju oleh `Admin`) → `ProgramStudi` (dituju oleh `CalonMahasiswa`) → `Dosen` (dituju oleh `ProgramStudi`).
3. **Lapisan Transaksi Akademik:** `Enrollment` (dituju oleh `Dosen`, `KRSValidator`, `TranscriptService`) → `Course` (dituju oleh `Admin`, `ProgramStudi`, `Enrollment`, `KRSValidator`).
4. **Lapisan Daun (`out-degree = 0` di luar pewarisan `User`):** `Schedule`, `Grade`, `Mahasiswa`, dan abstract base class `User`.

Urutan topologis ini membuktikan **0 circular dependency antarclass**. Relasi `Course "0..*" --> "0..*" Course : prasyarat` merupakan *self-association* yang sah secara domain (dengan aturan runtime bahwa mata kuliah tidak boleh mensyaratkan dirinya sendiri secara melingkar).
