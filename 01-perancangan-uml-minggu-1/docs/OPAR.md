# Dokumentasi OPAR — PBO Minggu 1 (Sevima Mini)

**OPAR** (*Observe, Plan, Act, Reflect*) adalah catatan refleksi terstruktur yang diwajibkan oleh **AI-First Development Charter** untuk membuktikan bahwa mahasiswa berperan sebagai **arsitek yang memegang kendali**, bukan sekadar menyalin hasil AI.

---

## 1. Observe (Mengamati Hasil AI)

Dari proses menjalankan **Prompt 1** (prompt baseline lembar tugas) hingga **Prompt 5** terhadap sistem akademik **Sevima Mini**, ditemukan beberapa fakta nyata pada output AI:

1. **Kelengkapan Domain Awal Belum Utuh (Prompt 1):**
   - Class inti `Payment` tidak muncul karena memang belum disebut dalam prompt baseline.
   - Atribut fundamental `username` dan `password` pada `User`, `semester` dan `tahunAkademik` pada `Enrollment`, serta pemisahan `jamMulai` dan `jamSelesai` pada `Schedule` terlewat.
   - Modul pendukung `ProgramStudi` dan `Attendance` (Presensi QR) belum direpresentasikan.
2. **Kesalahan Semantik Relasi UML (Prompt 1 & 2):**
   - AI cenderung "mengobral" *aggregation* (`o--`) pada relasi yang bukan *whole-part* (`Mahasiswa o-- Enrollment`, `Course o-- Enrollment`, `Course o-- Course : prasyarat`, dan `Dosen o-- Course`).
   - Pada Prompt 2, AI keliru menerapkan *composition* (`*--`) pada `Mahasiswa *-- Payment` dan `Schedule *-- Attendance`, padahal transaksi pembayaran SPP adalah *association* biasa (catatan keuangan tidak semestinya ikut musnah bersama status mahasiswa).
3. **Over-engineering vs Pelanggaran SRP (Prompt 1, 2, & 5):**
   - Pada Prompt 1, AI memunculkan 3 interface menggantung (`IAuthenticatable`, `IPrerequisiteChecker`, `IGradeCalculator`) tanpa kelas implementasi konkret.
   - Pada Prompt 2–4, logika bisnis KRS mulai tersebar pada `Mahasiswa.hitungTotalSKS()`, `Enrollment.validasiPrasyarat()`, dan `Schedule.generateQRToken()`, yang berisiko menciptakan *God Object* dan pelanggaran SRP.
4. **Circular Dependency Tersembunyi (Terdeteksi di Prompt 5):**
   - Gabungan `Course *-- Schedule`, `Schedule --> Dosen`, `Dosen ..> Enrollment`, dan `Course -- Enrollment` membentuk siklus `Course -> Schedule -> Dosen -> Enrollment -> Course`.
5. **Kekurangan Detail Kontrak Pasca-Refactor (Prompt 6):**
   - Meski arsitektur utama sudah bersih, beberapa getter penting (`Course.getSks()`, `Course.getPrasyarat()`, `Enrollment.getCourse()`), parameter `Payment.prosesPembayaran(nominal)`, method pengelolaan agregasi pada `ProgramStudi`, dan relasi `Admin ..> Mahasiswa` masih terlewat.

---

## 2. Plan (Merencanakan Perbaikan Desain)

Berdasarkan hasil pengamatan di atas, disusun rencana perbaikan bertahap dalam 5 fokus utama:

1. **Lengkapi Cakupan 6 Modul Secara Proporsional:** Menambahkan `Payment`, `ProgramStudi`, dan `Attendance`, melengkapi atribut/method kritis yang hilang, serta menghapus 3 interface kosong yang tidak relevan di Minggu 1.
2. **Luruskan Semantik Relasi UML dengan Uji Siklus Hidup:**
   - Gunakan *Composition* hanya jika bagian mati saat wadah dihapus (`Course *-- Schedule`, `Enrollment *-- Grade`).
   - Gunakan *Aggregation* hanya jika bagian tetap hidup mandiri (`ProgramStudi o-- Dosen`, `ProgramStudi o-- Mahasiswa`, `ProgramStudi o-- Course`).
   - Gunakan *Association* untuk pemecah *many-to-many* (`Enrollment`), prasyarat (`Course --> Course`), pengampuan (`Dosen --> Schedule`), pembayaran (`Payment`), dan presensi (`Attendance`).
3. **Perketat Encapsulation & Multiplicity:** Menjadikan atribut sensitif (`password`, `ipk`, `nilaiAngka`, `jumlah`) sebagai `private (-)`, membuka akses pewarisan terkendali dengan `protected (#)` untuk `nama` dan `email` pada `User`, serta melengkapi *multiplicity* pada seluruh relasi.
4. **Terapkan SRP & Putus Circular Dependency:** Memisahkan `KRSValidator` dan `TranscriptService` dari `Mahasiswa`/`Enrollment`, memindahkan `generateQRToken()` ke `Attendance`, serta menata seluruh asosiasi transaksi menjadi searah agar graf dependensi menjadi DAG (*Directed Acyclic Graph*).
5. **Audit Manual & Verifikasi Render:** Menyelaraskan seluruh getter/parameter/penamaan secara manual pada `class-diagram-final.mmd` lalu memverifikasi bahwa kedua diagram Mermaid berhasil dirender tanpa galat sintaks.

---

## 3. Act (Melaksanakan Perubahan)

Langkah nyata yang telah dilaksanakan:

1. Menyusun analisis domain lengkap (analisis kata benda–kata kerja, penyaringan class vs atribut, dan rancangan relasi) di [`docs/analisis-domain.md`](analisis-domain.md).
2. Menyimpan output asli Prompt 1 tanpa diubah pada [`diagrams/class-diagram.mmd`](../diagrams/class-diagram.mmd) sebagai *baseline* perbandingan.
3. Menjalankan 5 iterasi lanjutan (**Prompt 2** sampai **Prompt 6**) menggunakan struktur prompt 5 unsur (*Role, Context, Components, Constraints, Output Format*) dan mendokumentasikan seluruhnya pada [`prompts/ai-usage-log.md`](../prompts/ai-usage-log.md).
4. Menyaring rekomendasi audit Prompt 5 secara arsitektural — mengambil pemisahan `KRSValidator` dan `TranscriptService` serta penghapusan siklus, namun menolak penambahan service berlebihan (`PMBService`, `GradeService`, `AttendanceService`) dan tetap mempertahankan `tampilkanDashboard()` untuk *polymorphism*.
5. Melakukan **revisi manual langsung** pasca-Prompt 6 (7 kelompok revisi) untuk menghasilkan [`diagrams/class-diagram-final.mmd`](../diagrams/class-diagram-final.mmd) dan mendokumentasikan setiap alasannya pada [`docs/validasi-dan-revisi.md`](validasi-dan-revisi.md).

---

## 4. Reflect (Merefleksikan Hasil dan Pelajaran)

1. **Kualitas Prompt Menentukan Kualitas Desain Awal:** Prompt 1 yang belum menyebut `Payment`, *visibility modifier*, dan *multiplicity* terbukti langsung menghasilkan diagram yang tidak lengkap dan penuh asumsi AI (seperti 3 interface kosong). Penambahan konteks dan batasan eksplisit pada Prompt 2–6 meningkatkan akurasi hasil AI secara signifikan.
2. **AI Sangat Sering Keliru pada Relasi UML (*Aggregation* vs *Composition* vs *Association*):** Tanpa pengawasan arsitek, AI cenderung memakai *aggregation* atau *composition* hanya agar diagram tampak kaya notasi. Uji sederhana *"jika wadah dihapus, apakah bagiannya ikut mati?"* terbukti sangat efektif untuk mengoreksi kesalahan ini.
3. **Audit Circular Dependency Wajib Dilakukan Secara Graf, Bukan Sekadar Visual:** Siklus `Course -> Schedule -> Dosen -> Enrollment -> Course` nyaris tidak terlihat sekilas pada diagram yang padat, namun langsung terungkap ketika arah panah ditelusuri secara sistematis. Pembalikan `Dosen --> Schedule` dan asosiasi searah `Enrollment --> Course` menyelesaikan masalah secara bersih.
4. **AI Membantu Audit, tetapi Keputusan Trade-off Tetap Milik Arsitek:** Pada Prompt 5, AI merekomendasikan banyak service sekaligus; jika diikuti mentah-mentah, desain Minggu 1 justru menjadi terlalu rumit. Keputusan memilih hanya `KRSValidator` dan `TranscriptService` menjaga keseimbangan antara kepatuhan SRP dan kesederhanaan fondasi.
5. **Kesiapan untuk Tahap Berikutnya & Viva:** Dengan mendokumentasikan setiap keputusan secara sadar, desain 14 class pada `class-diagram-final.mmd` siap menjadi peta untuk perancangan *Use Case* & *Sequence Diagram* di Minggu 2 serta implementasi kode OOP mulai Minggu 3, sekaligus mudah dijelaskan secara lisan saat *viva* tanpa bergantung pada AI.
