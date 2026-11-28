# Naskah Video Tutorial — Tugas PBO Minggu 1 (Sevima Mini)

> **Catatan Transparansi:** Dokumen ini adalah naskah persiapan rekaman video tutorial. **Video belum direkam dan belum diunggah ke YouTube.** Mahasiswa akan merekam layar, suara, dan kamera sendiri mengikuti panduan ini, lalu mengunggahnya ke YouTube dan menambahkan tautannya pada `README.md` serta Edlink.

**Judul Video Disarankan:** `PBO Minggu 1 — Desain Class Diagram UML Sistem Akademik Sevima Mini dengan AI & Validasi SOLID`  
**Estimasi Durasi:** 8–12 menit  
**Gaya Penyampaian:** Natural seperti mahasiswa mempresentasikan tutorial langkah demi langkah, santai namun terstruktur, tanpa membaca kaku.

---

## Checklist Persiapan Rekaman

### 1. Audio (Suara)
- [ ] Mikrofon diuji terlebih dahulu (tidak pecah, tidak ada noise kipas/latar berlebih).
- [ ] Volume suara jelas dan stabil saat menjelaskan kode dan diagram.
- [ ] Rekaman uji coba 10 detik telah diputar ulang untuk memastikan audio masuk.

### 2. Kamera (Webcam / Facecam)
- [ ] Kamera aktif dan ditempatkan di sudut layar (misal pojok kanan bawah) agar tidak menutupi teks diagram atau kode.
- [ ] Pencahayaan wajah cukup jelas dan latar belakang rapi.
- [ ] Kontak mata sesekali ke kamera saat membuka, menjelaskan keputusan penting, dan menutup video.

### 3. Tampilan Layar (Screen Recording)
- [ ] Resolusi rekaman minimal 1080p (1920×1080) agar teks Mermaid, atribut, dan simbol visibility (`+`, `-`, `#`) terbaca jelas.
- [ ] Zoom editor VS Code / browser diperbesar (125%–150%) sehingga penonton tidak kesulitan membaca.
- [ ] Notifikasi desktop/chat dimatikan (*Do Not Disturb*).
- [ ] Tab yang sudah siap dibuka sebelum klik *Record*:
  1. VS Code membuka folder `PBO-Minggu-01` (`docs/analisis-domain.md`, `diagrams/class-diagram.mmd`, `diagrams/class-diagram-final.mmd`, `prompts/ai-usage-log.md`, `docs/validasi-dan-revisi.md`, `docs/OPAR.md`, `README.md`).
  2. Preview render Mermaid (VS Code Markdown/Mermaid Preview atau `mermaid.live`) serta gambar perbandingan di `screenshots/before-after/`.
  3. File PDF `docs/ADR-001-architecture-decisions.pdf` terbuka di PDF viewer / browser.

### 4. Kelengkapan Alur Langkah demi Langkah
- [ ] Pembukaan & tujuan tugas Minggu 1 (tanpa mencampur materi Minggu 2).
- [ ] Penjelasan requirement & analisis domain (kata benda & kata kerja).
- [ ] Penjelasan struktur 5 unsur prompt & demonstrasi Prompt 1.
- [ ] Penampilan hasil Class Diagram awal (`class-diagram.mmd`) dan temuan kesalahan AI.
- [ ] Ringkasan iterasi Prompt 2–6 dan revisi manual menuju `class-diagram-final.mmd`.
- [ ] Pembahasan `prompts/ai-usage-log.md` dan `docs/OPAR.md`.
- [ ] Pembahasan `docs/ADR-001-architecture-decisions.pdf`.
- [ ] Penunjukan struktur akhir folder project dan kesiapan push GitHub.

---

## Naskah Langkah demi Langkah (10 Segmen)

### Segmen 1 — Pembukaan & Memahami Requirement Sistem Akademis (±1 menit)
**[Tampilan Layar]:** Buka `README.md` dan `docs/analisis-domain.md` (Bagian 1).  
**[Narasi]:**
> "Halo semuanya, perkenalkan saya [Sebutkan Nama & NIM]. Di video ini saya akan mendemonstrasikan proses pengerjaan tugas Pemrograman Berorientasi Objek Minggu 1, yaitu **Membuat Desain Sistem Akademis dengan UML menggunakan Bantuan AI**.
>
> Proyek yang kita rancang sepanjang semester ini adalah **Sevima Mini**, sebuah sistem informasi akademik sederhana yang punya enam modul utama: PMB untuk penerimaan mahasiswa baru, KRS dengan aturan maksimal 24 SKS, prasyarat, bebas jadwal bentrok dan bebas daftar ganda, lalu modul Jadwal & Ruangan, Nilai & Transkrip, Keuangan atau Pembayaran SPP, dan Presensi pakai QR Code.
>
> Khusus di Minggu 1 ini, fokus kita adalah analisis domain, *prompt engineering* secara bertahap, pembuatan Class Diagram UML, validasi hasil AI, dokumentasi AI Usage Log + OPAR, serta laporan ADR PDF. Untuk Use Case dan Sequence Diagram nanti baru dikerjakan di Minggu 2."

---

### Segmen 2 — Identifikasi Class, Atribut, Method, dan Relasi (±1,5 menit)
**[Tampilan Layar]:** Gulir `docs/analisis-domain.md` (Bagian 2–5).  
**[Narasi]:**
> "Sebelum langsung minta AI bikin diagram, langkah pertama yang penting adalah analisis domain memakai teknik **kata benda dan kata kerja** dari kalimat kebutuhan.
>
> Dari sini, tidak semua kata benda langsung saya jadikan class. Contohnya, NIM cukup jadi atribut private di `Mahasiswa`, bukan class sendiri. Sebaliknya, entitas yang punya data dan perilaku mandiri baru saya jadikan class: pertama hierarki `User` sebagai kelas abstrak dengan empat turunan yaitu `Mahasiswa`, `Dosen`, `Admin`, dan `CalonMahasiswa`; kedua lima class inti yaitu `Course`, `Enrollment`, `Schedule`, `Grade`, dan `Payment`; serta class pendukung yang memang punya alasan jelas seperti `ProgramStudi` untuk relasi *aggregation*, `Attendance` untuk fondasi presensi QR, lalu `KRSValidator` dan `TranscriptService` agar `Mahasiswa` tidak berubah jadi *God Object*.
>
> Di sini juga kita sudah menetapkan prinsip dasarnya: hubungan *many-to-many* antara `Mahasiswa` dan `Course` harus dipecah lewat `Enrollment`, dan `Grade` menempel ke `Enrollment` dengan *composition*, bukan langsung ke `Mahasiswa`."

---

### Segmen 3 — Menulis Prompt Pertama (±1 menit)
**[Tampilan Layar]:** Buka `prompts/ai-usage-log.md` bagian **Prompt 1**.  
**[Narasi]:**
> "Sekarang kita masuk ke *prompt engineering*. Prompt yang baik minimal memuat lima unsur: **Role**, **Context**, **Components**, **Constraints**, dan **Output Format**.
>
> Untuk **Prompt 1**, saya berangkat dari prompt baseline di lembar tugas: peran sebagai arsitek sistem, konteks sistem akademik Sevima Mini, komponen dasar `User` + 4 turunannya, `Course`, `Enrollment`, `Schedule`, dan `Grade`, batasan prinsip SOLID serta *composition*/*aggregation*, dan format output Mermaid `classDiagram`. Sengaja kita mulai dari baseline supaya proses iterasinya nyata dan terlihat bagaimana desain berkembang."

---

### Segmen 4 — Menjalankan Prompt Menggunakan AI (±1 menit)
**[Tampilan Layar]:** Tunjukkan isi Prompt 1 di `prompts/ai-usage-log.md` dan buka `diagrams/class-diagram.mmd` (bisa juga mendemonstrasikan eksekusi prompt ke LLM / memperlihatkan hasil eksekusi yang tersimpan).  
**[Narasi]:**
> "Setelah Prompt 1 dijalankan ke AI, hasil mentahnya langsung saya simpan di file `diagrams/class-diagram.mmd` tanpa diedit dulu, supaya nanti bisa kita bandingkan *before-after*-nya secara transparan.
>
> Dari satu kali prompt, AI memang cepat menghasilkan kerangka Mermaid. Tapi ingat aturan AI-First Development Charter: AI bisa terlihat meyakinkan padahal ada kesalahan arsitektur yang cukup fatal kalau kita langsung salin."

---

### Segmen 5 — Menampilkan Hasil Class Diagram Awal (±1 menit)
**[Tampilan Layar]:** Tampilkan hasil render `diagrams/class-diagram.mmd` (atau gambar *before* di `screenshots/before-after/`).  
**[Narasi]:**
> "Mari kita lihat hasil render Class Diagram awal dari Prompt 1. Sekilas memang rapi, sudah ada `User <<abstract>>`, `Course *-- Schedule`, dan `Enrollment *-- Grade`.
>
> Tapi kalau kita bedah lebih kritis, ada empat kekurangan nyata:
> Pertama, class inti **`Payment` belum ada**.
> Kedua, atribut penting hilang: `username` dan `password` di `User` hilang, `semester` dan `tahunAkademik` di `Enrollment` hilang, lalu `Schedule` cuma punya satu field `jam` padahal cek bentrok butuh `jamMulai` dan `jamSelesai`.
> Ketiga, AI keliru memakai *aggregation* (`o--`) pada `Enrollment`, prasyarat `Course`, dan `Dosen o-- Course`.
> Keempat, AI malah memunculkan 3 interface kosong (`IAuthenticatable`, `IPrerequisiteChecker`, `IGradeCalculator`) tanpa kelas implementasinya."

---

### Segmen 6 — Memvalidasi dan Memperbaiki Hasil AI lewat Iterasi Prompt 2–6 (±1,5 menit)
**[Tampilan Layar]:** Tunjukkan ringkasan Prompt 2 sampai Prompt 6 di `prompts/ai-usage-log.md`.  
**[Narasi]:**
> "Karena itu, saya melakukan iterasi prompt secara terarah sampai total 6 prompt:
> - Di **Prompt 2**, saya menambahkan `Payment`, `ProgramStudi`, `Attendance`, melengkapi atribut yang hilang, dan menghapus 3 interface kosong. Hasilnya lengkap, tapi AI ternyata malah salah memakai *composition* pada `Mahasiswa *-- Payment`.
> - Di **Prompt 3**, saya perbaiki semua relasi UML dengan uji siklus hidup: *composition* hanya untuk `Course *-- Schedule` dan `Enrollment *-- Grade`; *aggregation* hanya untuk `ProgramStudi` ke `Dosen` dan `Mahasiswa` karena kalau prodi ditutup dosen tetap ada; sedangkan `Enrollment`, `Payment`, `Attendance`, dan prasyarat diubah ke *association*.
> - Di **Prompt 4**, saya perketat *encapsulation*: `password` dan `ipk` tetap private (`-`), `nama` dan `email` dibuat protected (`#`) di `User`, semua bilangan desimal diseragamkan ke `double`, dan seluruh multiplicity dilengkapi.
> - Di **Prompt 5**, saya minta AI mengaudit desain terhadap prinsip SOLID dan *circular dependency*. Ini bagian yang menarik: audit menemukan siklus tersembunyi `Course -> Schedule -> Dosen -> Enrollment <-> Course`, plus pelanggaran SRP seperti `Mahasiswa.hitungTotalSKS()`, `Enrollment.validasiPrasyarat()`, dan `Schedule.generateQRToken()`.
> - Di **Prompt 6**, saya saring rekomendasinya agar tidak *over-engineering*—cukup pisahkan `KRSValidator` dan `TranscriptService`, pindahkan `generateQRToken()` ke `Attendance`, lalu balik arah `Dosen --> Schedule` dan buat asosiasi transaksi searah supaya siklusnya benar-benar putus."

---

### Segmen 7 — Menjelaskan Revisi Manual & Diagram Final (±1,5 menit)
**[Tampilan Layar]:** Buka `docs/validasi-dan-revisi.md`, lalu tampilkan render `diagrams/class-diagram-final.mmd` (serta perbandingan `screenshots/before-after/`).  
**[Narasi]:**
> "Walaupun hasil Prompt 6 sudah jauh lebih sehat, saya tetap melakukan **audit dan revisi manual** sebelum menyimpannya sebagai `diagrams/class-diagram-final.mmd`.
>
> Ada beberapa perbaikan manual penting yang saya lakukan: mengganti `adminId` yang redundan dengan `userId` menjadi `kodeAdmin`; menambahkan getter yang sebelumnya lupa dibuat oleh AI seperti `Course.getSks()`, `Course.getPrasyarat()`, dan `Enrollment.getCourse()` supaya `KRSValidator` dan `TranscriptService` bisa bekerja tanpa merusak enkapsulasi; menambahkan parameter `nominal` pada `Payment.prosesPembayaran()`; menambahkan method `tambahDosen` dan `tambahMahasiswa` di `ProgramStudi`; serta menggambarkan relasi eksplisit `Admin ..> Mahasiswa` untuk penerbitan NIM.
>
> Hasil akhirnya bisa kita lihat di diagram final ini: total 14 class, jumlah method paling banyak hanya 7 method di `Enrollment` dan 5 method di `Mahasiswa`—jadi aman dari *God Object*—seluruh atribut sensitif private, relasi UML akurat, dan graf ketergantungannya terbukti asiklik tanpa *circular dependency*."

---

### Segmen 8 — Menampilkan AI Usage Log dan OPAR (±1 menit)
**[Tampilan Layar]:** Tunjukkan `prompts/ai-usage-log.md` dan `docs/OPAR.md`.  
**[Narasi]:**
> "Sesuai AI-First Development Charter, seluruh proses tadi saya dokumentasikan secara transparan di `prompts/ai-usage-log.md`—mulai dari tujuan penggunaan AI, 6 prompt terbaik beserta unsur-unsurnya, ringkasan output aktual, sampai perbandingan hasil AI dan revisi manual.
>
> Selain itu ada juga `docs/OPAR.md` berisi siklus *Observe, Plan, Act, Reflect*. Pelajaran terbesar yang saya tulis di bagian *Reflect* adalah: AI sangat membantu mempercepat draf dan menemukan siklus dependensi, tetapi keputusan semantik relasi UML dan menjaga desain agar tidak *over-engineering* tetap harus dikendalikan oleh kita sebagai arsitek."

---

### Segmen 9 — Menjelaskan Keputusan Arsitektur dalam ADR PDF (±1,5 menit)
**[Tampilan Layar]:** Buka `docs/ADR-001-architecture-decisions.pdf` dan gulir perlahan tiap bagiannya.  
**[Narasi]:**
> "Berikutnya adalah laporan **ADR-001: Keputusan Arsitektur Class Diagram Sistem Akademis Sevima Mini** dalam format PDF.
>
> Di sini saya menuliskan enam bagian utama: **Context** tentang tantangan 6 modul Sevima Mini; **Decision** yang menjelaskan alasan `User` abstrak, konversi `CalonMahasiswa` ke objek `Mahasiswa` baru saat diterima PMB, `Enrollment` sebagai pemecah *many-to-many*, `Grade` pada `Enrollment`, aturan *composition* vs *aggregation*, dan pemisahan `KRSValidator` + `TranscriptService`.
>
> Lalu ada **Alternatives Considered** dan **Trade-offs**—misalnya keputusan asosiasi searah membuat desain bebas siklus meski konsekuensinya daftar KRS mahasiswa diambil lewat service/query, bukan langsung dari objek `Mahasiswa`. Kemudian bagian **Consequences** terhadap implementasi Minggu 3–16 dan kemudahan *unit testing*.
>
> Terakhir di bagian **Design Patterns**, saya tulis secara jujur: di Minggu 1 yang benar-benar diterapkan adalah *Polymorphic Dispatch* pada `User` dan *Domain Service Separation*, sedangkan *Strategy*, *Factory*, dan *Observer* baru dicatat sebagai kandidat tahap lanjutan, tidak diklaim seolah-olah sudah diterapkan sekarang."

---

### Segmen 10 — Menunjukkan Hasil Akhir Project & Penutup (±0,5 menit)
**[Tampilan Layar]:** Tampilkan struktur folder lengkap `PBO-Minggu-01` di VS Code Explorer dan `README.md`.  
**[Narasi]:**
> "Terakhir, ini struktur lengkap folder project `PBO-Minggu-01`: ada folder `diagrams` berisi diagram awal dan final, `prompts` berisi AI Usage Log, `docs` berisi analisis domain, validasi dan revisi, OPAR, serta ADR PDF, folder `screenshots/before-after` berisi hasil render perbandingan diagram, folder `video` untuk naskah ini, dan `README.md` sebagai ringkasan proyek.
>
> Seluruh pekerjaan juga sudah disiapkan untuk di-push ke GitHub dengan riwayat commit bertahap. Sekian presentasi tugas PBO Minggu 1 dari saya, terima kasih sudah menonton dan sampai jumpa di tahap refinement Minggu 2!"
