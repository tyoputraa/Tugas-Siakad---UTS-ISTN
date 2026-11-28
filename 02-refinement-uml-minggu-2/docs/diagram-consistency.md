# Laporan Sinkronisasi Lintas Diagram — Sevima Mini (Minggu 2)

Dokumen ini memverifikasi keterlacakan dan konsistensi 1-ke-1 antara keempat file diagram final pada folder `diagrams/`:
1. **Class Diagram Final:** [`diagrams/class-diagram.mmd`](../diagrams/class-diagram.mmd)
2. **Use Case Diagram Final:** [`diagrams/usecase-diagram.mmd`](../diagrams/usecase-diagram.mmd)
3. **Sequence Diagram PMB:** [`diagrams/sequence-pmb.mmd`](../diagrams/sequence-pmb.mmd)
4. **Sequence Diagram Validasi KRS:** [`diagrams/sequence-krs.mmd`](../diagrams/sequence-krs.mmd)

---

## 1. Verifikasi Participant Sequence Diagram terhadap Class Diagram

### A. Sequence Diagram PMB (`sequence-pmb.mmd`)

| Participant di Sequence PMB | Class / Interface di `class-diagram.mmd` | Jenis | Status Sinkron |
| :--- | :--- | :--- | :---: |
| `CalonMahasiswa` | `CalonMahasiswa` *(turunan `User`)* | Actor / Domain Entity | **Sinkron** |
| `Admin` | `Admin` *(turunan `User`)* | Actor / Domain Entity | **Sinkron** |
| `PMBService` | `PMBService` | Application Service | **Sinkron** |
| `PMBRepository` | `PMBRepository` (`<<interface>>`) | Persistence Abstraction | **Sinkron** |
| `UserFactory` | `UserFactory` | Factory Pattern | **Sinkron** |
| `Mahasiswa` | `Mahasiswa` *(turunan `User`)* | Domain Entity | **Sinkron** |
| `NotificationService` | `NotificationService` *(impl. `EventListener`)* | Observer / Service | **Sinkron** |

### B. Sequence Diagram Validasi KRS (`sequence-krs.mmd`)

| Participant di Sequence KRS | Class / Interface di `class-diagram.mmd` | Jenis | Status Sinkron |
| :--- | :--- | :--- | :---: |
| `Mahasiswa` | `Mahasiswa` *(turunan `User`, impl. `IPengisiKRS`)* | Actor / Domain Entity | **Sinkron** |
| `KRSManager` | `KRSManager` | Application Service | **Sinkron** |
| `KRSValidator` | `KRSValidator` *(memakai `ValidationRule`)* | Domain Validator | **Sinkron** |
| `CourseRepository` | `CourseRepository` (`<<interface>>`) | Persistence Abstraction | **Sinkron** |
| `EnrollmentRepository` | `EnrollmentRepository` (`<<interface>>`) | Persistence Abstraction | **Sinkron** |
| `ScheduleService` | `ScheduleService` | Domain Service | **Sinkron** |
| `NotificationService` | `NotificationService` *(impl. `EventListener`)* | Observer / Service | **Sinkron** |
| `DosenPA` (`DosenPA (Dosen)`) | `Dosen` *(atribut `-isDosenPA boolean`, impl. `IPenyetujuKRS`)* | Peran dari Class `Dosen` | **Sinkron** |

> **Catatan Peran `DosenPA`:** Sesuai materi kuliah Minggu 2, aktor menggambarkan **peran**, bukan objek terpisah; pada `class-diagram.mmd`, peran Dosen Pembimbing Akademik direpresentasikan oleh class `Dosen` (dengan atribut `-isDosenPA boolean` dan interface `IPenyetujuKRS`).

---

## 2. Verifikasi 1-ke-1 Pemanggilan Method (Sequence ↔ Class Diagram)

### A. Method pada Sequence PMB

| Pemanggilan di `sequence-pmb.mmd` | Signature di `class-diagram.mmd` | Status |
| :--- | :--- | :---: |
| `PMBService.daftarCalonMahasiswa(calon)` | `+daftarCalonMahasiswa(calon CalonMahasiswa) String` | **Cocok** |
| `PMBService.validasiFormulirDanData(calon)` | `-validasiFormulirDanData(calon CalonMahasiswa) boolean` | **Cocok** |
| `PMBRepository.simpanCalon(calon)` | `+simpanCalon(calon CalonMahasiswa) String` | **Cocok** |
| `PMBService.tolakPendaftaran(noDaftar, admin, alasan)` | `+tolakPendaftaran(noDaftar String, admin Admin, alasan String) void` | **Cocok** |
| `PMBRepository.updateStatusSeleksi(noDaftar, status)` | `+updateStatusSeleksi(noDaftar String, status String) void` | **Cocok** |
| `PMBService.verifikasiDanSetujui(noDaftar, admin, prodi)` | `+verifikasiDanSetujui(noDaftar String, admin Admin, prodi ProgramStudi) Mahasiswa` | **Cocok** |
| `PMBRepository.cariByNoPendaftaran(noDaftar)` | `+cariByNoPendaftaran(noDaftar String) CalonMahasiswa` | **Cocok** |
| `UserFactory.buatMahasiswa(calon, prodi)` | `+buatMahasiswa(calon CalonMahasiswa, prodi ProgramStudi) Mahasiswa` | **Cocok** |
| `UserFactory.generateNIM(tahun, prodi.kodeProdi)` | `+generateNIM(tahun int, kodeProdi String) String` | **Cocok** |
| `PMBRepository.simpanMahasiswa(mahasiswa)` | `+simpanMahasiswa(mahasiswa Mahasiswa) boolean` | **Cocok** |
| `NotificationService.onEvent(eventType, payload)` | `+onEvent(eventType String, payload Map~String, String~) void` | **Cocok** |
| `NotificationService.kirimNotifikasiAkunPMB(mahasiswa)` | `+kirimNotifikasiAkunPMB(mahasiswa Mahasiswa) boolean` | **Cocok** |
| `NotificationService.logErrorDanAntrekanRetry(payload)` | `-logErrorDanAntrekanRetry(payload Map~String, String~) void` | **Cocok** |

### B. Method pada Sequence Validasi KRS

| Pemanggilan di `sequence-krs.mmd` | Signature di `class-diagram.mmd` | Status |
| :--- | :--- | :---: |
| `KRSManager.submitKRS(mahasiswa, daftarCourse, semester)` | `+submitKRS(mahasiswa Mahasiswa, daftarCourse List~Course~, semester String) ValidationResult` | **Cocok** |
| `KRSValidator.validasiKRS(mahasiswa, daftarCourse, semester)` | `+validasiKRS(mahasiswa Mahasiswa, daftarCourse List~Course~, semester String) ValidationResult` | **Cocok** |
| `EnrollmentRepository.getRiwayatNilaiLulus(mahasiswa.nim)` | `+getRiwayatNilaiLulus(nim String) List~Enrollment~` | **Cocok** |
| `EnrollmentRepository.getEnrollmentAktif(mahasiswa.nim, semester)` | `+getEnrollmentAktif(nim String, semester String) List~Enrollment~` | **Cocok** |
| `CourseRepository.getPrasyarat(course.kodeMK)` | `+getPrasyarat(kodeMK String) List~Course~` | **Cocok** |
| `CourseRepository.getJadwalByCourse(course.kodeMK)` | `+getJadwalByCourse(kodeMK String) List~Schedule~` | **Cocok** |
| `KRSValidator.hitungTotalSKS(daftarCourse, enrollmentAktif)` | `-hitungTotalSKS(daftarCourse List~Course~, enrollmentAktif List~Enrollment~) int` | **Cocok** |
| `ValidationResult.tambahError(pesan)` | `+tambahError(pesan String) void` | **Cocok** |
| `ScheduleService.getJadwalMahasiswa(mahasiswa.nim, semester)` | `+getJadwalMahasiswa(nim String, semester String) List~Schedule~` | **Cocok** |
| `ScheduleService.cekJadwalBentrok(daftarScheduleGabungan)` | `+cekJadwalBentrok(daftarSchedule List~Schedule~) List~String~` | **Cocok** |
| `KRSManager.simpanKRSPending(mahasiswa, daftarCourse, semester)` | `+simpanKRSPending(mahasiswa Mahasiswa, daftarCourse List~Course~, semester String) boolean` | **Cocok** |
| `EnrollmentRepository.simpanEnrollment(enrollment)` | `+simpanEnrollment(enrollment Enrollment) boolean` | **Cocok** |
| `NotificationService.onEvent("KRS_SUBMITTED", payload)` | `+onEvent(eventType String, payload Map~String, String~) void` | **Cocok** |
| `NotificationService.kirimNotifikasiKRSPending(dosenPA, mahasiswa)` | `+kirimNotifikasiKRSPending(dosenPA Dosen, mahasiswa Mahasiswa) boolean` | **Cocok** |

---

## 3. Keterlacakan Use Case Diagram ↔ Class Diagram & Sequence Diagram

| Modul / Use Case (`usecase-diagram.mmd`) | Aktor | Realisasi di Class Diagram & Sequence |
| :--- | :--- | :--- |
| `Login` | Mahasiswa, Dosen, Admin Akademik | `User.login(username, password)` |
| `Mendaftar Calon Mahasiswa` (`«include»` `Mengisi Formulir PMB`, `Mengunggah Berkas PMB`) | Calon Mahasiswa, Sistem PMB | `CalonMahasiswa.isiFormulir()`, `unggahBerkas()`, `PMBService.daftarCalonMahasiswa()`, `PMBRepository.simpanCalon()` (Fase 1 `sequence-pmb.mmd`) |
| `Verifikasi Berkas PMB`, `Approve Pendaftaran PMB` (`«include»` `Membuat Data Mahasiswa Baru & NIM`), `Menolak Pendaftaran PMB` | Admin Akademik, Sistem PMB | `Admin.verifikasiBerkas()`, `PMBService.verifikasiDanSetujui()`, `PMBService.tolakPendaftaran()`, `UserFactory.buatMahasiswa()` + `generateNIM()`, `NotificationService.onEvent()` (Fase 2 `sequence-pmb.mmd`) |
| `Melihat Mata Kuliah` | Mahasiswa | `Course`, `CourseRepository.cariByKode()` |
| `Mengisi KRS` (`«include»` `Cek Prasyarat`, `Cek Batas SKS (Maks 24)`, `Cek Jadwal Bentrok`, `Cek Pendaftaran Ganda`) | Mahasiswa | `IPengisiKRS`, `KRSManager.submitKRS()`, `KRSValidator.validasiKRS()`, 4 implementasi `ValidationRule`, `ScheduleService`, `EnrollmentRepository`, `NotificationService` (`sequence-krs.mmd`) |
| `Approve KRS`, `Menolak KRS`, `Ajukan Revisi KRS` (`«extend»` `Approve KRS`) | Dosen / Dosen PA, Mahasiswa | `IPenyetujuKRS`, `Dosen.setujuiEnrollment()`, `Dosen.tolakEnrollment()`, `Enrollment.ubahStatus()` |
| `Melihat Jadwal Kuliah` | Mahasiswa | `Schedule`, `ScheduleService.getJadwalMahasiswa()` |
| `Input Nilai`, `Melihat Nilai`, `Generate / Melihat Transkrip`, `Melihat Daftar Mahasiswa` | Dosen, Mahasiswa | `IPenilai`, `Dosen.inputNilai()`, `Grade` (*composition* pada `Enrollment`), `TranscriptService.hitungIPS()` / `hitungIPK()` / `generateTranskrip()` |
| `Melakukan Pembayaran SPP`, `Bayar Denda Keterlambatan` (`«extend»` `Melakukan Pembayaran SPP`) | Mahasiswa | `Payment.prosesPembayaran(nominal)`, `Payment.hitungDenda(hariTerlambat)` (atribut `-denda`, `-batasBayar`) |
| `Mengelola Data Mahasiswa`, `Mengelola Mata Kuliah`, `Mengelola Jadwal`, `Mengelola Data Akademik` | Admin Akademik | `Admin.kelolaCourse()`, `Admin.kelolaSchedule()`, `ProgramStudi` |

---

## 4. Ringkasan Verifikasi Ketentuan Wajib Sinkronisasi

- [x] Semua participant pada `sequence-pmb.mmd` (7 participant) dan `sequence-krs.mmd` (8 participant) memiliki class/peran yang sesuai di `class-diagram.mmd`.
- [x] Seluruh 14 ketidaksinkronan yang ditemukan pada audit **Prompt 7** (nama method `updateStatus` → `updateStatusSeleksi`, parameter `course` → `course.kodeMK`, parameter `mahasiswa` → `mahasiswa.nim`, penambahan `CourseRepository.getJadwalByCourse()`, pemanggilan `KRSManager.simpanKRSPending()` & `NotificationService.kirimNotifikasiKRSPending()`, pemindahan blok *async* ke setelah `deactivate` pemanggil sinkron, serta penambahan use case `Menolak Pendaftaran PMB`) telah diperbaiki tuntas.
- [x] Relasi `Mahasiswa`–`Course` tetap dipecah melalui `Enrollment`, dan `Grade` tetap melekat pada `Enrollment` melalui *Composition* `1` ke `0..1`.
- [x] `UserFactory` digunakan pada proses PMB, `KRSManager` mendelegasikan validasi ke `KRSValidator`, dan `NotificationService` digunakan konsisten secara *asynchronous* (`-)`) pada kedua skenario.
- [x] Tidak ada class yang muncul di satu diagram tanpa alasan yang jelas (entitas pendukung seperti `Attendance` dipertahankan dari Minggu 1 sebagai fondasi modul ke-6 Presensi QR Code Sevima Mini).
- [x] Hasil verifikasi otomatis (`validate_m2.py`): **0 missing visibility modifier**, **0 unbalanced activation**, **0 circular dependency**, dan **maksimal 7 method** per class.
