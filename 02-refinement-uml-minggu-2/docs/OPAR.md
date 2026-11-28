# Dokumentasi OPAR — PBO Minggu 2 (Refinement & Skenario Sevima Mini)

Catatan **OPAR** (*Observe, Plan, Act, Reflect*) ini mendokumentasikan siklus berpikir kritis selama proses penyempurnaan desain UML Minggu 2 sesuai **AI-First Development Charter**.

---

## 1. Observe (Mengamati Masalah dari Hasil AI)

Selama mengeksekusi **7 prompt** untuk Use Case Diagram, Sequence Diagram PMB, Sequence Diagram KRS, dan Refinement Class Diagram, ditemukan masalah-masalah nyata berikut pada output AI:

1. **Anti-Pattern God Object pada Sequence KRS Awal (Prompt 3):** Ketika diberikan 6 langkah KRS dari PDF tanpa daftar participant eksplisit, AI meletakkan seluruh logika pada satu partisipan tunggal bernama `Sistem` tanpa `loop`, tanpa *self-call*, dan hanya memakai satu cabang `Gagal Validasi` generik.
2. **Absennya Alternate Flow & Blocking Notification pada Sequence PMB Awal (Prompt 2):** Output pertama PMB hanya memuat *happy path* dan memanggil `NotificationService` secara *synchronous* (`->>+`), sehingga kegagalan pengiriman email berpotensi memblokir atau membatalkan proses persetujuan admin.
3. **Regresi Struktural Tersembunyi pada Class Diagram (Prompt 5):** Saat diminta memperluas diagram Minggu 1 dengan SOLID & *design patterns*, AI secara diam-diam merusak beberapa bagian Minggu 1 yang sebelumnya sudah benar: menghapus pewarisan `User <|-- CalonMahasiswa`, menghilangkan relasi prasyarat `Course --> Course` dan `ProgramStudi o-- Dosen`, mengembalikan `Mahasiswa *-- Payment` ke *composition*, serta memunculkan ulang `Mahasiswa.hitungIPK()` yang menduplikasi `TranscriptService`.
4. **Ketidaksinkronan Lintas Diagram (Terungkap di Prompt 6 & Prompt 7):**
   - `ValidationRule.validate` dan `KRSManager.submitKRS` tidak membawa parameter `semester` padahal repository dan `ScheduleService` membutuhkannya.
   - 14 ketidakcocokan antara Sequence Diagram (Prompt 4) dan kontrak Class Diagram: nama method berbeda (`updateStatus` vs `updateStatusSeleksi`, method tak terdaftar `periksaBerkas`), jumlah argumen berbeda (`simpanEnrollment` 2 vs 1 argumen), lupa memanggil `CourseRepository.getJadwalByCourse()`, blok *async* `NotificationService` berada di dalam aktivasi sinkron `PMBRepository`/`EnrollmentRepository`, dan Use Case Diagram belum mencantumkan `Menolak Pendaftaran PMB`.
5. **Keterbatasan Audit Mandiri AI (Prompt 6):** Meskipun AI mampu menemukan 5 kelemahan kontrak & SRP yang tajam di Prompt 6, AI **tidak menyadari** 4 regresi struktural yang ia ciptakan sendiri di Prompt 5.

---

## 2. Plan (Merencanakan Perbaikan Desain)

Disusun lima langkah perbaikan terukur untuk mengatasi seluruh temuan di atas:

1. **Pecah God Object Menjadi Arsitektur Modular Monolith:** Memisahkan layanan per modul (`PMBService`, `KRSManager`, `KRSValidator`, `ScheduleService`, `TranscriptService`, `NotificationService`) serta membatasi tiap class tetap ramping (< 10 method).
2. **Terapkan SOLID Penuh & 3 Design Patterns Tanpa Over-Engineering:**
   - *Factory Pattern:* `UserFactory` untuk pembuatan `Mahasiswa` + generator NIM (`tahun + kodeProdi + nomorUrut`).
   - *Strategy Pattern + OCP:* `ValidationRule` + 4 kelas aturan + `ValidationResult` (mengumpulkan seluruh error validasi sekaligus).
   - *Observer Pattern + DIP:* `EventListener` + `NotificationService` + `NotificationChannel` (`EmailNotificationChannel`) dengan pengiriman *asynchronous* (`-)`) terisolasi.
   - *ISP & DIP:* Interface peran kecil (`IPengisiKRS`, `IPenyetujuKRS`, `IPenilai`) dan abstraksi repository (`PMBRepository`, `CourseRepository`, `EnrollmentRepository`).
3. **Pulihkan Seluruh Regresi Minggu 1:** Mengembalikan `User <|-- CalonMahasiswa`, `Course --> Course` (prasyarat), `ProgramStudi o-- Dosen`, `Payment --> Mahasiswa` (*association*), `#nama`/`#email`, `-username`, `+updatePassword()`, dan menghapus `Mahasiswa.hitungIPK()`.
4. **Sinkronkan 1-ke-1 Seluruh 4 Diagram:** Menerapkan seluruh 14 koreksi Prompt 7, menyeimbangkan `activate`/`deactivate` di sekitar fragmen `alt/else`, serta memindahkan blok *async* ke luar aktivasi pemanggil sinkron.
5. **Verifikasi Otomatis & Visual:** Menjalankan skrip audit graf (cek visibility, jumlah method, 0 *circular dependency*, sinkronisasi method) dan merender seluruh diagram *before–after* serta menggabungkan 4 diagram final ke `Final-UML-diagram.pdf`.

---

## 3. Act (Melaksanakan Perubahan)

Perubahan nyata yang telah dikerjakan pada repository `PBO-Minggu-02`:

1. Membuat tinjauan menyeluruh desain Minggu 1 pada [`docs/review-minggu-1.md`](review-minggu-1.md) dan menjaga salinan [`diagrams/class-diagram-minggu-1.mmd`](../diagrams/class-diagram-minggu-1.mmd) tanpa mengubah folder `PBO-Minggu-01`.
2. Memfinalisasi keempat diagram sinkron:
   - [`diagrams/class-diagram.mmd`](../diagrams/class-diagram.mmd) (34 class/interface, 69 relasi, maks 7 method per class, 0 *circular dependency*, 0 *missing visibility*).
   - [`diagrams/usecase-diagram.mmd`](../diagrams/usecase-diagram.mmd) (5 aktor di luar boundary `Sevima Mini`, 7 `<<include>>` dan 2 `<<extend>>` berarah tepat, termasuk `Menolak Pendaftaran PMB`).
   - [`diagrams/sequence-pmb.mmd`](../diagrams/sequence-pmb.mmd) (13 langkah *happy path*, 7 *alternate flow*, *sync* vs *async*, isolasi kegagalan email).
   - [`diagrams/sequence-krs.mmd`](../diagrams/sequence-krs.mmd) (8 participant modular, `loop`, *self-call* 24 SKS, 6 *alternate flow*, pengumpulan semua error dalam 1 `ValidationResult`, notifikasi *async* ke `DosenPA`).
3. Memverifikasi konsistensi dan graf bebas siklus secara otomatis serta mendokumentasikan hasilnya pada [`docs/diagram-consistency.md`](diagram-consistency.md), [`docs/validasi-dan-revisi.md`](validasi-dan-revisi.md), [`prompts/ai-usage-log.md`](../prompts/ai-usage-log.md), dan [`docs/ADR-002-refinement.pdf`](ADR-002-refinement.pdf).

---

## 4. Reflect (Refleksi dan Pelajaran Utama)

1. **Diagram Perilaku (*Sequence*) Menguji Ketangguhan Diagram Struktur (*Class*):** Di Minggu 1, class diagram tampak cukup rapi di atas kertas. Namun begitu diuji oleh skenario nyata PMB dan validasi KRS di Minggu 2, langsung terlihat kebutuhan `PMBService`, `UserFactory`, `KRSManager`, `ScheduleService`, repository interface, dan parameter `semester` yang sebelumnya belum terpikirkan.
2. **AI Rentan Mengalami *Regression* Saat Melakukan Ekspansi Besar:** Ketika diminta merevisi diagram dari 14 class menjadi 30+ class (Prompt 5), AI fokus memenuhi komponen baru tetapi melupakan relasi lama yang sudah benar (`CalonMahasiswa` sebagai subclass `User`, prasyarat `Course`, dan *association* `Payment`). Membandingkan hasil baru terhadap *baseline* Minggu 1 adalah langkah wajib.
3. **Alternate Flow & Async Isolation Lebih Penting daripada Sekadar Happy Path:** Memisahkan pengiriman email/notifikasi secara *asynchronous* (`-)`) setelah pemanggil sinkron selesai (*deactivate*) mencegah masalah nyata di produksi (kegagalan server email tidak membatalkan pendaftaran mahasiswa yang sudah lulus).
4. **Arsitektur Modular Monolith adalah Titik Keseimbangan Terbaik:** Memecah *God Object* ke service modular + *Factory/Observer/Strategy* memberikan manfaat SOLID dan kemudahan *unit testing* tanpa menanggung kompleksitas jaringan dan *deployment* dari *microservices*. Desain ini kini siap diturunkan langsung menjadi kode modul PMB pada Minggu 3–4.
