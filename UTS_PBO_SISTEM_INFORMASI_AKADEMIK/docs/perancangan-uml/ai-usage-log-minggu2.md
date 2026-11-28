# AI Usage Log — PBO Minggu 2 (Refinement & Skenario Sevima Mini)

Dokumen ini disusun sesuai **AI-First Development Charter** mata kuliah Pemrograman Berorientasi Objek (PBO). Seluruh **7 prompt terbaik** di bawah ini benar-benar dijalankan secara berurutan pada sesi AI LLM terpisah, diaudit secara kritis, dan direvisi secara manual sebelum difinalisasi.

---

## 1. Informasi Penggunaan AI (Sesuai Charter)

- **Minggu / Tahap:** Minggu 2 — Refinement & Skenario (Use Case Diagram, Sequence Diagram PMB & KRS, Refactor SOLID & Design Patterns)
- **Proyek / Fitur:** Sevima Mini — Sistem Informasi Akademik Sederhana
- **Tool AI yang Digunakan:** LLM Gemini Flash (sesi iterasi terpisah tanpa modifikasi file langsung, agar setiap output mencerminkan hasil murni dari prompt yang ditulis)
- **Tujuan Penggunaan AI:**
  1. Menghasilkan draf awal Use Case Diagram, Sequence Diagram PMB, dan Sequence Diagram KRS berbasis teks Mermaid.
  2. Mempercepat perluasan Class Diagram Minggu 1 menuju arsitektur modular yang menerapkan 5 prinsip SOLID (*S-O-L-I-D*) dan 3 *design pattern* (*Factory, Observer, Strategy*).
  3. Membantu mengaudit kelemahan desain (termasuk mendeteksi risiko kontrak method & ketidaksinkronan lintas diagram) sebagai pembanding bagi audit manual arsitek.
- **Kepatuhan Charter:** Tidak ada data pribadi/kredensial/rahasia dalam prompt; tidak ada klaim output AI fiktif; seluruh regresi dan kesalahan AI dicatat transparan.

---

## 2. Tabel Ringkasan 7 Prompt Terbaik, Output AI, dan Revisi Manual

| No | Prompt | Output AI | Revisi Manual | Alasan Revisi |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **Generator Use Case Diagram** (5 aktor, boundary `Sevima Mini`, `<<include>>` & `<<extend>>`) | Menghasilkan Mermaid `flowchart LR` lengkap dengan 4 `<<include>>` pada KRS dan 2 `<<extend>>`, namun penjelasan `Ajukan Revisi KRS` keliru ("setelah disetujui"), `Calon Mahasiswa` belum memakai `<<include>>` ke formulir/berkas, `Sistem PMB` hanya terhubung ke 1 use case, dan belum ada `Menolak Pendaftaran PMB`. | Menambahkan `<<include>>` PMB (daftar → isi formulir & unggah berkas), menambah `Menolak Pendaftaran PMB`, memperluas asosiasi `Sistem PMB`, meluruskan kondisi `<<extend>>` revisi KRS saat ditolak Dosen PA, dan memberi styling visual UML. | Menyempurnakan semantik UML `<<include>>`/`<<extend>>`, simetri skenario PMB dengan Sequence Diagram, serta keterbacaan visual (*Diagram Consistency & UML Semantics*). |
| 2 | **Generator Sequence Diagram PMB Awal** (alur dasar pendaftaran s.d. email akun) | Menghasilkan 7 participant dengan *happy path* murni tanpa satu pun cabang `alt`, tanpa `generateNIM()`, serta pengiriman email dilakukan secara *synchronous* (`->>+`). | Disimpan sebagai bukti *before* (`sequence-pmb-before.png`), lalu ditingkatkan pada Prompt 4 dan revisi manual (7 cabang `alt`, *async* `-)` terisolasi). | Sequence diagram tanpa *alternate flow* melanggar ketentuan tugas; email *synchronous* menyebabkan proses approval macet atau ikut gagal jika server email bermasalah (*Fault Isolation & Async Messaging*). |
| 3 | **Generator Sequence Diagram KRS Awal** (6 langkah dasar dari lembar tugas PDF) | AI menaruh **seluruh logika di satu partisipan tunggal bernama `Sistem`** (indikasi *God Object*), tanpa `loop`, tanpa *self-call* 24 SKS, hanya `else Gagal Validasi` generik, dan notifikasi *synchronous*. | Disimpan sebagai bukti *before* (`sequence-krs-before.png`), lalu dipecah total menjadi 6 kolaborator modular pada Prompt 4 dan revisi manual. | Membuktikan risiko nyata *God Object* saat prompt kurang spesifik; dipecah agar selaras dengan SRP dan Class Diagram modular (*SRP & Anti-God Object*). |
| 4 | **Penambahan Alternate Flow, Error Handling, Sync/Async & Loop** (PMB & KRS) | Berhasil memecah partisipan modular, menambah `loop`, `self-call`, pengumpulan semua error di `ValidationResult`, pesan *async* `-)`, dan seluruh cabang `alt`. Namun terdapat ketidakcocokan nama method (`updateStatus`, `periksaBerkas`, `simpanEnrollment` 2 argumen), argumen `course`/`mahasiswa` alih-alih `kodeMK`/`nim`, lupa `getJadwalByCourse`, serta blok *async* berada sebelum `deactivate` pemanggil sinkron. | Menyelaraskan seluruh 14 temuan sinkronisasi (hasil Prompt 7) dan menyeimbangkan seluruh pasangan `activate`/`deactivate` di sekitar fragmen `alt/else` agar 100% valid bagi parser Mermaid. | Memastikan keterlacakan 1-ke-1 antara Class Diagram dan Sequence Diagram serta mencegah *async* tampak memblokir pemanggil sinkron (*Model Consistency & Lifecycle Accuracy*). |
| 5 | **Revisi Class Diagram Minggu 2** (SOLID lengkap + Factory, Observer, Strategy, DIP) | Menghasilkan 33 class/interface menerapkan Strategy `ValidationRule`, Observer `EventListener`, `UserFactory`, ISP (`IPengisiKRS`, `IPenyetujuKRS`, `IPenilai`), dan Repository DIP. **Namun AI memunculkan 4 regresi kritis:** menghapus `User <|-- CalonMahasiswa`, menghapus `Course --> Course` (prasyarat) & `ProgramStudi o-- Dosen`, mengembalikan `Mahasiswa *-- Payment` ke *composition*, serta memunculkan kembali `Mahasiswa.hitungIPK()`. | Memulihkan seluruh 4 regresi secara manual, menambahkan parameter `semester` pada `ValidationRule`/`KRSManager`, menambahkan `Payment.-batasBayar`, mengubah payload event ke `Map~String, String~`, dan menyamakan seluruh signature method terhadap Sequence PMB & KRS. | Menjaga integritas desain Minggu 1 yang sudah benar (*Inheritance, Aggregation, Association, Encapsulation, SRP*) sekaligus mengintegrasikan perbaikan SOLID Minggu 2. |
| 6 | **Audit SOLID, Refactor God Object & 5 Kelemahan Terbesar** (terhadap output Prompt 5) | AI secara jeli menemukan 5 kelemahan nyata: `ValidationRule`/`KRSManager` kurang parameter `semester`, duplikasi `Mahasiswa.hitungIPK()`, `Payment` kurang `-batasBayar`, payload event *stringly-typed*, dan catatan DIP/aggregate. Namun audit AI **luput** mendeteksi 4 regresi besar pada output Prompt 5 (`CalonMahasiswa` lepas dari `User`, prasyarat hilang, `Payment` jadi *composition*). | Menerapkan perbaikan valid dari Prompt 6 (`semester`, hapus `hitungIPK()`, `-batasBayar`, `Map` payload), menolak pemisahan berlebihan yang membuat over-engineering di Minggu 2, serta menambahkan perbaikan manual untuk 4 regresi yang luput dari AI. | Menunjukkan peran arsitek manusia: AI efektif menemukan ketidakkonsistenan parameter & SRP, tetapi verifikasi akhir terhadap regresi struktural tetap wajib dilakukan manual (*Critical Validation*). |
| 7 | **Audit Sinkronisasi Lintas 3 Diagram** (Use Case vs Sequence PMB & KRS vs Class Diagram) | Menemukan **14 ketidaksinkronan presisi** antara output Prompt 1, Prompt 4, dan kontrak Class Diagram (nama method, parameter, posisi *deactivate* async, serta absennya `Menolak Pendaftaran PMB` di Use Case). | Menerapkan seluruh 14 perbaikan ke `class-diagram.mmd`, `usecase-diagram.mmd`, `sequence-pmb.mmd`, dan `sequence-krs.mmd`, lalu memverifikasinya secara otomatis dengan skrip `validate_m2.py` dan render visual Mermaid v11. | Menjamin sinkronisasi penuh ketiga jenis diagram sesuai kriteria penilaian rubrik tertinggi (*Cross-Diagram Consistency*). |

---

## 3. Dokumentasi Lengkap 7 Prompt Terbaik (Memuat 5 Unsur Prompt)

### Prompt 1 — Generator Use Case Diagram Sevima Mini
- **Role:** Senior Software Architect dan UML Designer.
- **Context:** Tugas PBO Minggu 2 Sevima Mini (PMB, KRS maks 24 SKS, Jadwal, Nilai & Transkrip, Pembayaran SPP).
- **Requirement:** Mermaid `flowchart LR` dengan system boundary `Sevima Mini`, 5 aktor di luar boundary (`Mahasiswa`, `Dosen`, `Admin Akademik`, `Calon Mahasiswa`, `Sistem PMB`), seluruh use case utama, 5 relasi `<<include>>` (arah base → included), dan 2 relasi `<<extend>>` (arah extension → base).
- **Constraints:** Arah panah UML akurat, tidak ada use case level UI ("klik tombol simpan"), sintaks Mermaid valid.
- **Output Format:** Blok kode Mermaid `flowchart LR` + penjelasan singkat alasan setiap `<<include>>` dan `<<extend>>`.
- **Ringkasan Hasil:** Berhasil membentuk struktur dasar boundary & relasi KRS/SPP; direvisi manual untuk menambah `<<include>>` PMB, `Menolak Pendaftaran PMB`, memperluas `Sistem PMB`, meluruskan narasi `<<extend>>` revisi KRS, dan styling visual.

### Prompt 2 — Generator Sequence Diagram PMB (Draf Awal)
- **Role:** Senior Software Architect dan UML Designer.
- **Context:** Tahap awal pemodelan skenario Penerimaan Mahasiswa Baru (PMB) Sevima Mini.
- **Requirement:** Alur 6 langkah dasar dari pendaftaran calon mahasiswa, penyimpanan `PMBRepository`, verifikasi `Admin`, pembuatan `Mahasiswa` + NIM via `UserFactory`, hingga email via `NotificationService`.
- **Constraints:** Participant `CalonMahasiswa`, `Admin`, `PMBService`, `PMBRepository`, `UserFactory`, `Mahasiswa`, `NotificationService`; format Mermaid `sequenceDiagram`.
- **Output Format:** Hanya blok kode Mermaid `sequenceDiagram`.
- **Ringkasan Hasil:** Hanya menghasilkan *happy path* tanpa fragmen `alt` dan pengiriman email bersifat *synchronous* (`->>+`). Disimpan sebagai pembanding *before* (`sequence-pmb-before.png`).

### Prompt 3 — Generator Sequence Diagram Validasi KRS (Draf Awal dari PDF)
- **Role:** Senior Software Architect dan UML Designer.
- **Context:** Tahap awal pemodelan skenario validasi KRS mengacu pada 6 langkah prompt contoh di lembar tugas PDF.
- **Requirement:** Mahasiswa submit KRS → cek prasyarat → cek batas 24 SKS → cek jadwal bentrok → status `Pending Approval` → notifikasi ke Dosen PA.
- **Constraints:** Format Mermaid `sequenceDiagram` valid.
- **Output Format:** Hanya blok kode Mermaid `sequenceDiagram`.
- **Ringkasan Hasil:** AI menghasilkan anti-pattern **God Object** dengan satu partisipan tunggal `Sistem`, tanpa `loop`, tanpa error spesifik, dan notifikasi *synchronous*. Disimpan sebagai bukti *before* (`sequence-krs-before.png`).

### Prompt 4 — Penambahan Alternate Flow, Error Handling, Sync/Async & Pemecahan God Object
- **Role:** Senior Software Architect dan UML Designer.
- **Context:** Penyempurnaan Sequence PMB dan Sequence KRS dari draf awal yang kurang *alternate flow* dan mengandung *God Object* `Sistem`.
- **Requirement:** Dua diagram lengkap: (1) PMB dengan 7 `alt`, `generateNIM()`, *async* `-)` ke `NotificationService`, dan isolasi kegagalan email; (2) KRS dengan 8 participant modular, `loop` tiap mata kuliah, `self-call` hitung SKS (maks 24), 6 `alt`, pengumpulan seluruh error dalam 1 `ValidationResult`, dan notifikasi *async* ke `DosenPA`.
- **Constraints:** Pembedaan tegas `->>` vs `-->>` vs `-)`, aktivasi seimbang, sintaks Mermaid valid.
- **Output Format:** 2 blok kode Mermaid `sequenceDiagram` siap render.
- **Ringkasan Hasil:** Struktur skenario dan error handling terbentuk sangat lengkap; beberapa ketidaksinkronan nama method/parameter dan posisi `deactivate` *async* selanjutnya terungkap pada audit Prompt 7 dan diselesaikan secara manual.

### Prompt 5 — Revisi Class Diagram Minggu 2 (SOLID Lengkap & Design Patterns)
- **Role:** Senior Software Architect dan OOP Mentor.
- **Context:** Perluasan 14 class Minggu 1 menjadi arsitektur modular Minggu 2 siap implementasi Minggu 3–4 dan sinkron dengan Use Case serta Sequence PMB/KRS.
- **Requirement:** Pertahankan entitas domain Minggu 1 (+ `Payment.denda`), tambahkan service modular (`PMBService`, `KRSManager`, `KRSValidator`, `ScheduleService`, `TranscriptService`, `NotificationService`), 3 repository interface + `NotificationChannel`, *Factory* (`UserFactory`), *Observer* (`EventListener`), *Strategy* (`ValidationRule` + 4 rules + `ValidationResult`), dan 3 interface ISP (`IPengisiKRS`, `IPenyetujuKRS`, `IPenilai`).
- **Constraints:** Visibility modifier lengkap, `-password`/`-ipk` private, 0 circular dependency, < 20 method per class, Mermaid valid.
- **Output Format:** Hanya blok kode Mermaid `classDiagram`.
- **Ringkasan Hasil:** Berhasil menyusun 33 class/interface dengan seluruh 5 prinsip SOLID & 3 pattern, namun terjadi 4 regresi struktural terhadap Minggu 1 yang selanjutnya dipulihkan secara manual.

### Prompt 6 — Audit SOLID, Refactor God Object & 5 Kelemahan Terbesar
- **Role:** Senior Software Architect dan OOP Code Reviewer.
- **Context:** Audit kritis terhadap Class Diagram hasil Prompt 5 sebelum finalisasi.
- **Requirement:** Evaluasi S-O-L-I-D, urutkan 5 kelemahan terbesar berdasarkan risiko, cek God Object / 20+ method / circular dependency, dan beri rekomendasi konkret skala Modular Monolith.
- **Constraints:** Hanya berbasis temuan nyata pada diagram Prompt 5, jangan mengarang pelanggaran, hindari *microservices*.
- **Output Format:** Daftar terstruktur (5 Kelemahan Terbesar, Evaluasi S-O-L-I-D & God Object, Rekomendasi Perbaikan Final).
- **Ringkasan Hasil:** Mengungkap 5 temuan nyata (`semester` hilang pada `ValidationRule`/`KRSManager`, duplikasi `Mahasiswa.hitungIPK()`, `Payment` tanpa `-batasBayar`, payload event *stringly-typed*, dan catatan DIP) yang disaring dan diterapkan pada diagram final.

### Prompt 7 — Audit Sinkronisasi Lintas 3 Diagram
- **Role:** Senior Software Architect dan QA Model Reviewer.
- **Context:** Pemeriksaan konsistensi 1-ke-1 antara Use Case Diagram (Prompt 1), Sequence PMB & KRS (Prompt 4), dan kontrak Class Diagram final.
- **Requirement:** Bandingkan seluruh participant, nama method, parameter, dan siklus hidup aktivasi terhadap kontrak 9 service/repository/factory target.
- **Constraints:** Hanya laporkan ketidaksinkronan nyata; fokus keterlacakan 1-ke-1 lintas diagram.
- **Output Format:** Tabel temuan ketidaksinkronan dan perbaikan presisi.
- **Ringkasan Hasil:** Menemukan 14 ketidaksinkronan spesifik yang seluruhnya diperbaiki manual pada keempat file `.mmd` final dan diverifikasi otomatis.

---

## 4. Transparansi Penggunaan AI & Kesiapan Viva

- Seluruh file *before* (output mentah AI) dan *after* (hasil iterasi + revisi manual) dirender nyata ke folder [`screenshots/before-after/`](../screenshots/before-after/).
- Keputusan arsitektur dan *trade-off* (termasuk alasan memilih **Modular Monolith** alih-alih satu class besar atau *microservices*) dijelaskan lengkap pada [`docs/ADR-002-refinement.pdf`](../docs/ADR-002-refinement.pdf) dan [`docs/OPAR.md`](../docs/OPAR.md).
- Semua keputusan relasi, arah panah, prinsip SOLID, dan pola desain dapat dijelaskan secara lisan tanpa bantuan AI.
