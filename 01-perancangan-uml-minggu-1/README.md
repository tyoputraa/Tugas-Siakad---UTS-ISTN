# Tugas PBO Minggu 1 — Desain Sistem Akademis Sevima Mini dengan UML dan AI

**Mata Kuliah:** Pemrograman Berorientasi Objek (PBO)  
**Tahap:** Minggu 1 — Eksplorasi & Prompt Engineering  
**Proyek:** **Sevima Mini** (Sistem Informasi Akademik Sederhana)

> **Catatan Ruang Lingkup:** Repository ini khusus mencakup deliverable **Minggu 1** (analisis domain, Class Diagram UML, iterasi prompt engineering, validasi & revisi manual, AI Usage Log, OPAR, ADR PDF, dan naskah video). Deliverable Minggu 2 (*Use Case Diagram*, *Sequence Diagram* PMB/KRS, dan refinement skenario) belum dikerjakan di tahap ini.

---

## 1. Deskripsi Proyek Sevima Mini

**Sevima Mini** adalah sistem informasi akademik skala kampus kecil yang dirancang pada Minggu 1–2 dan akan diimplementasikan secara bertahap dari Minggu 3 hingga Minggu 16. Sistem ini mencakup enam modul utama:

1. **PMB (Penerimaan Mahasiswa Baru):** Pendaftaran calon mahasiswa, verifikasi berkas oleh admin, dan pembuatan akun `Mahasiswa` baru beserta penerbitan NIM.
2. **KRS (Kartu Rencana Studi):** Pengambilan mata kuliah per semester dengan validasi batas maksimal **24 SKS**, kelulusan prasyarat, bebas jadwal bentrok, bebas pendaftaran ganda, serta persetujuan Dosen PA.
3. **Jadwal & Ruangan:** Pengelolaan jadwal kelas per mata kuliah (hari, jam mulai, jam selesai, ruangan, dan dosen pengampu).
4. **Nilai & Transkrip:** Input nilai angka & nilai huruf pada setiap `Enrollment`, perhitungan IPS/IPK, dan penyusunan transkrip.
5. **Keuangan / Pembayaran SPP:** Pencatatan tagihan dan status pelunasan SPP mahasiswa per semester (detail bank/payment gateway diabstraksikan untuk tahap implementasi keuangan).
6. **Presensi QR Code:** Validasi token QR dan pencatatan kehadiran mahasiswa berdasarkan jadwal kuliah aktif.

---

## 2. Tujuan Tugas Minggu 1

- Menerjemahkan kebutuhan bisnis sistem akademis ke dalam struktur OOP melalui analisis kata benda dan kata kerja.
- Menyusun prompt terstruktur (5 unsur: *Role, Context, Components, Constraints, Output Format*) dan mengiterasinya secara nyata untuk menghasilkan Class Diagram UML.
- Menerapkan 5 pilar OOP (*Class/Object, Encapsulation, Inheritance, Polymorphism, Abstraction*) dan *Single Responsibility Principle (SRP)* tanpa menciptakan *God Object* maupun *circular dependency*.
- Mengaudit dan merevisi output AI secara kritis serta mendokumentasikannya secara transparan sesuai **AI-First Development Charter** (AI Usage Log, OPAR, dan ADR PDF).

---

## 3. Ringkasan Analisis Domain

Detail lengkap tersedia di [`docs/analisis-domain.md`](docs/analisis-domain.md). Melalui penyaringan kata benda dan kata kerja, tidak semua kata benda dijadikan class (misalnya `NIM`, `NIDN`, `SKS`, `ruangan`, dan `qrToken` cukup menjadi atribut; entitas luar ruang lingkup seperti gedung/bank diabaikan atau diabstraksikan).

Fondasi sistem terdiri atas **14 class**:
- **Hierarki User (5 class):** `User` *(abstract)* → `Mahasiswa`, `Dosen`, `Admin`, `CalonMahasiswa`.
- **Class Inti Wajib (5 class):** `Course`, `Enrollment`, `Schedule`, `Grade`, `Payment`.
- **Class Pendukung Domain & SRP (4 class):** `ProgramStudi` (relasi *aggregation* sahih), `Attendance` (fondasi presensi QR), `KRSValidator` (validasi aturan KRS), dan `TranscriptService` (perhitungan IPS/IPK dan transkrip).

---

## 4. Penjelasan Class Diagram Final

Diagram final disimpan pada [`diagrams/class-diagram-final.mmd`](diagrams/class-diagram-final.mmd), sedangkan output asli AI dari Prompt 1 disimpan tanpa modifikasi di [`diagrams/class-diagram.mmd`](diagrams/class-diagram.mmd) sebagai pembanding *before-after*.

### Sorotan Keputusan Desain Utama
- **Inheritance & Polymorphism:** `User` bersifat `<<abstract>>` dengan method abstrak `+tampilkanDashboard()*` dan `+getRole()*` yang di-override oleh keempat subclass.
- **Encapsulation:** Seluruh atribut sensitif (`password`, `userId`, `username`, `ipk`, `nilaiAngka`, `jumlah`) bersifat `private (-)`; atribut `nama` dan `email` pada `User` bersifat `protected (#)` agar dapat diakses subclass secara terkendali.
- **Pemecahan Many-to-Many:** Hubungan `Mahasiswa` dan `Course` dipecah oleh `Enrollment` secara searah (`Enrollment "0..*" --> "1" Mahasiswa` dan `Enrollment "0..*" --> "1" Course`).
- **Relasi Nilai (`Grade`):** Terhubung ke `Enrollment` melalui *Composition* (`Enrollment "1" *-- "0..1" Grade`), bukan langsung ke `Mahasiswa`.
- **Composition vs Aggregation vs Association:**
  - *Composition (`*--`):* `Course *-- Schedule` dan `Enrollment *-- Grade` (bagian kehilangan makna jika wadah dihapus).
  - *Aggregation (`o--`):* `ProgramStudi o-- Dosen`, `ProgramStudi o-- Mahasiswa`, dan `ProgramStudi o-- Course` (bagian tetap hidup mandiri jika prodi ditutup/dilebur).
  - *Association (`-->`):* Prasyarat `Course --> Course`, pengampuan `Dosen --> Schedule`, tagihan `Payment --> Mahasiswa`, serta presensi `Attendance --> Mahasiswa` & `Schedule`.
- **Anti God Object & Bebas Siklus:** Jumlah method tertinggi hanya **7 method** (`Enrollment`), `Mahasiswa` hanya **5 method**, dan seluruh graf relasi terverifikasi berbentuk **DAG (0 circular dependency)**.

---

## 5. Cara Melihat atau Merender Diagram Mermaid

File `.mmd` dapat dilihat dan dirender dengan salah satu cara berikut:

1. **Langsung di GitHub:** Buka file [`diagrams/class-diagram-final.mmd`](diagrams/class-diagram-final.mmd) di repository GitHub — GitHub merender sintaks Mermaid secara otomatis.
2. **Mermaid Live Editor:** Salin isi [`diagrams/class-diagram-final.mmd`](diagrams/class-diagram-final.mmd) lalu tempel ke [https://mermaid.live](https://mermaid.live) untuk melihat preview interaktif atau mengekspor PNG/SVG.
3. **VS Code:** Pasang ekstensi *Markdown Preview Mermaid Support* atau *Mermaid Preview* (misal `bierner.markdown-mermaid`), lalu buka file `.mmd` untuk melihat preview lokal.
4. **Hasil Render Tersimpan:** Gambar hasil render perbandingan *before-after* tersedia pada folder [`screenshots/before-after/`](screenshots/before-after/).

---

## 6. Ringkasan Validasi dan Revisi Manual

Detail audit 11 kriteria dan perbandingan lengkap tersedia di [`docs/validasi-dan-revisi.md`](docs/validasi-dan-revisi.md). Perbaikan kritis yang benar-benar dilakukan dari hasil AI awal menuju desain final meliputi:

1. Menambahkan class inti `Payment` serta class pendukung `ProgramStudi` dan `Attendance`, dan menghapus 3 interface menggantung (`IAuthenticatable`, `IPrerequisiteChecker`, `IGradeCalculator`) dari output Prompt 1.
2. Melengkapi atribut kritis yang hilang (`username`, `password`, `semester`, `tahunAkademik`, `jamMulai`, `jamSelesai`).
3. Mengoreksi kesalahan *aggregation* pada `Enrollment`, prasyarat `Course`, dan `Dosen o-- Course`, serta kesalahan *composition* pada `Mahasiswa *-- Payment` dan `Schedule *-- Attendance`.
4. Memperketat *encapsulation* (`protected` untuk `nama`/`email`, `private` untuk atribut sensitif, keseragaman tipe `double`) dan melengkapi seluruh *multiplicity*.
5. Memisahkan `KRSValidator` dan `TranscriptService`, memindahkan `generateQRToken()` ke `Attendance`, serta memutus *circular dependency* (`Course -> Schedule -> Dosen -> Enrollment <-> Course`).
6. Revisi manual pasca-Prompt 6: mengganti `adminId` redundan menjadi `kodeAdmin`, melengkapi getter penting (`getSks()`, `getPrasyarat()`, `getCourse()`, `getSemester()`, `getStatusKehadiran()`), menambahkan parameter `nominal` pada `Payment.prosesPembayaran()`, melengkapi method agregasi di `ProgramStudi`, dan menambahkan relasi `Admin ..> Mahasiswa`.

---

## 7. Dokumentasi Penggunaan AI

Seluruh penggunaan AI dicatat secara jujur dan dapat ditelusuri:
- **AI Usage Log (6 Prompt Terbaik + Output Aktual + Analisis):** [`prompts/ai-usage-log.md`](prompts/ai-usage-log.md)
- **Refleksi OPAR (*Observe, Plan, Act, Reflect*):** [`docs/OPAR.md`](docs/OPAR.md)
- **Architecture Decision Record (ADR-001 PDF):** [`docs/ADR-001-architecture-decisions.pdf`](docs/ADR-001-architecture-decisions.pdf)

---

## 8. Struktur Folder Project

```text
PBO-Minggu-01/
│
├── diagrams/
│   ├── class-diagram.mmd                    # Output mentah AI dari Prompt 1 (before)
│   └── class-diagram-final.mmd              # Class Diagram final setelah iterasi & revisi manual (after)
│
├── prompts/
│   └── ai-usage-log.md                      # 6 prompt terbaik, ringkasan output, & transparansi AI
│
├── docs/
│   ├── analisis-domain.md                   # Analisis 6 modul, kata benda/kerja, class & relasi
│   ├── validasi-dan-revisi.md               # Audit 11 kriteria & rincian revisi manual
│   ├── OPAR.md                              # Catatan Observe, Plan, Act, Reflect
│   └── ADR-001-architecture-decisions.pdf   # Laporan ADR-001 (PDF, 3 halaman)
│
├── screenshots/
│   └── before-after/                        # Bukti render perbandingan diagram before vs after
│
├── video/
│   └── video-script.md                      # Naskah video tutorial 10 segmen & checklist rekaman
│
└── README.md                                # Dokumentasi utama repository
```

---

## 9. Daftar Deliverables Minggu 1

| Deliverable | Lokasi File | Status |
| :--- | :--- | :---: |
| Analisis Domain Sevima Mini | [`docs/analisis-domain.md`](docs/analisis-domain.md) | Selesai |
| Class Diagram Awal (AI Prompt 1) | [`diagrams/class-diagram.mmd`](diagrams/class-diagram.mmd) | Selesai |
| Class Diagram Final (Revisi Manual) | [`diagrams/class-diagram-final.mmd`](diagrams/class-diagram-final.mmd) | Selesai |
| Validasi & Perbandingan Revisi | [`docs/validasi-dan-revisi.md`](docs/validasi-dan-revisi.md) | Selesai |
| AI Usage Log (6 Prompt) | [`prompts/ai-usage-log.md`](prompts/ai-usage-log.md) | Selesai |
| Dokumentasi OPAR | [`docs/OPAR.md`](docs/OPAR.md) | Selesai |
| Laporan ADR-001 (PDF ≥ 1 halaman) | [`docs/ADR-001-architecture-decisions.pdf`](docs/ADR-001-architecture-decisions.pdf) | Selesai |
| Naskah Video Tutorial + Checklist | [`video/video-script.md`](video/video-script.md) | Selesai (Siap Direkam) |
| Bukti Render Before–After | [`screenshots/before-after/`](screenshots/before-after/) | Selesai (`before-prompt1.png`, `after-final.png`) |

---

## 10. Tautan Pengumpulan (Diisi Setelah Unggah Manual)

> Tautan berikut sengaja dibiarkan sebagai placeholder sampai repository benar-benar di-push ke GitHub dan video selesai direkam serta diunggah ke YouTube oleh mahasiswa.

- **Repository GitHub:** `[Tambahkan URL GitHub setelah git push berhasil]`
- **Video Tutorial YouTube:** `[Tambahkan URL YouTube setelah video direkam dan diunggah]`
- **Pengumpulan Edlink:** `[Bagikan link video YouTube, link GitHub, dan file ADR-001-architecture-decisions.pdf di Edlink]`

---

## 11. Checklist Pengumpulan Tugas Minggu 1

### Deliverable Teknis & Dokumentasi
- [x] Analisis domain sistem akademis selesai (`docs/analisis-domain.md`).
- [x] Class Diagram mencakup hierarki `User` abstrak (`Mahasiswa`, `Dosen`, `Admin`, `CalonMahasiswa`).
- [x] Class inti `Course`, `Enrollment`, `Schedule`, `Grade`, dan `Payment` tersedia lengkap.
- [x] Seluruh atribut dan method memiliki *visibility modifier* (`+`, `-`, `#`); `password` bersifat `private`.
- [x] Relasi *inheritance*, *association*, *aggregation*, dan *composition* digunakan secara tepat.
- [x] *Multiplicity* tertulis lengkap pada setiap relasi yang relevan.
- [x] Tidak ada *God Object* (maksimal 7 method per class).
- [x] Tidak ada *circular dependency* (terverifikasi DAG).
- [x] Diagram Mermaid terverifikasi berhasil dirender tanpa syntax error.
- [x] Prompt AI berjumlah 6 (rentang 5–7) dan terdokumentasi lengkap beserta output aktual.
- [x] Perbandingan hasil AI dan revisi manual tersedia (`docs/validasi-dan-revisi.md`).
- [x] AI Usage Log dan OPAR tersedia (`prompts/ai-usage-log.md`, `docs/OPAR.md`).
- [x] ADR PDF minimal 1 halaman selesai (`docs/ADR-001-architecture-decisions.pdf`).
- [x] README dan naskah video tutorial selesai.
- [x] Tidak ada deliverable Minggu 2 yang dikerjakan.

### Tindakan Manual Mahasiswa Sebelum Submit ke Edlink
- [ ] Rekam video tutorial (layar, suara, dan kamera) mengikuti [`video/video-script.md`](video/video-script.md).
- [ ] Unggah video ke channel YouTube dan pastikan visibilitas dapat diakses dosen (*Public* atau *Unlisted*).
- [ ] Push repository ini ke GitHub (dengan commit bertahap) dan lengkapi link GitHub & YouTube pada bagian 10 di atas.
- [ ] Kumpulkan tautan video YouTube, tautan GitHub, dan file `docs/ADR-001-architecture-decisions.pdf` pada tugas Edlink.
