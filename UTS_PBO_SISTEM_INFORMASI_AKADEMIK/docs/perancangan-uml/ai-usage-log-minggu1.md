# AI Usage Log — PBO Minggu 1 (Sevima Mini)

Dokumen ini disusun secara transparan sesuai **AI-First Development Charter** mata kuliah Pemrograman Berorientasi Objek (PBO). Seluruh prompt, ringkasan output, temuan kesalahan AI, dan revisi manual di bawah ini mencerminkan proses pengerjaan yang **benar-benar dijalankan**.

---

## 1. Informasi & Tujuan Penggunaan AI

- **Proyek:** Sevima Mini — Sistem Informasi Akademik Sederhana
- **Tahap:** Minggu 1 — Eksplorasi & Prompt Engineering (Class Diagram UML)
- **Model AI yang Digunakan:** LLM Gemini Flash (melalui sesi iterasi asisten AI terpisah agar respons terhadap setiap prompt murni berdasarkan instruksi prompt tersebut)
- **Tujuan Penggunaan AI:**
  1. Mempercepat pembuatan draf awal Class Diagram UML berbasis teks (Mermaid) dari hasil analisis domain.
  2. Melakukan iterasi terstruktur untuk melengkapi class, atribut, method, relasi UML, *visibility modifier*, dan *multiplicity*.
  3. Membantu mengaudit desain terhadap prinsip SOLID (*Single Responsibility Principle*) dan mendeteksi *circular dependency* sebelum dilakukan validasi serta revisi manual akhir.
- **Kepatuhan AI-First Development Charter:**
  - Tidak memasukkan data pribadi, kredensial asli, atau data rahasia ke dalam prompt.
  - Seluruh output AI diaudit secara kritis dan tidak disalin mentah-mentah tanpa validasi.
  - Perubahan desain disimpan secara bertahap dan dapat dijelaskan tanpa bantuan AI.

---

## 2. Daftar 6 Prompt Terbaik dan Hasil Eksekusinya

Setiap prompt disusun memuat 5 unsur anatomi prompt yang baik: **Role**, **Context**, **Components**, **Constraints**, dan **Output Format**.

---

### Prompt 1 — Generate Class Diagram Awal (Baseline)

**Unsur Prompt:**
- **Role:** Arsitek sistem.
- **Context:** Perancangan awal Class Diagram UML sistem akademik Sevima Mini (mengacu pada contoh prompt baseline lembar tugas).
- **Components:** `User` base class (`Mahasiswa`, `Dosen`, `Admin`, `CalonMahasiswa`), `Course`, `Enrollment`, `Schedule`, `Grade`.
- **Constraints:** Terapkan prinsip SOLID, composition untuk relasi kuat, aggregation untuk relasi lemah.
- **Output Format:** Mermaid `classDiagram` saja tanpa penjelasan panjang.

**Teks Prompt Aktual:**
> Anda adalah arsitek sistem. Buat class diagram UML untuk sistem akademik Sevima Mini dengan komponen berikut:
> - User sebagai base class (Mahasiswa, Dosen, Admin, CalonMahasiswa)
> - Course dengan atribut kode, nama, SKS, prasyarat
> - Enrollment yang hubungkan Mahasiswa dan Course
> - Schedule dengan hari, jam, ruangan
> - Grade untuk nilai mahasiswa
>
> Terapkan prinsip SOLID. Gunakan composition untuk relasi kuat dan aggregation untuk relasi lemah. Output dalam format Mermaid classDiagram saja tanpa penjelasan panjang.

**Ringkasan Output Aktual AI (tersimpan utuh di [`diagrams/class-diagram.mmd`](../diagrams/class-diagram.mmd)):**
- Menghasilkan 9 class (`User <<abstract>>`, `Mahasiswa`, `Dosen`, `Admin`, `CalonMahasiswa`, `Course`, `Schedule`, `Enrollment`, `Grade`) plus 3 interface tambahan (`IAuthenticatable`, `IPrerequisiteChecker`, `IGradeCalculator`).
- Relasi `Course *-- Schedule` dan `Enrollment *-- Grade` sudah memakai *composition*.

**Temuan Kritis dari Output 1:**
1. Class inti **`Payment` tidak ada** (karena memang belum disebutkan pada prompt baseline).
2. Atribut penting hilang: `username` dan `password` pada `User`, `semester` dan `tahunAkademik` pada `Enrollment`, serta `Schedule` hanya memakai satu atribut `jam` (bukan `jamMulai` & `jamSelesai`).
3. Relasi *aggregation* (`o--`) dipakai secara keliru pada `Mahasiswa o-- Enrollment`, `Course o-- Enrollment`, `Course o-- Course : prasyarat`, dan `Dosen o-- Course`.
4. Tiga interface (`IAuthenticatable`, `IPrerequisiteChecker`, `IGradeCalculator`) muncul tanpa kelas implementasi konkret (*over-engineering*).

---

### Prompt 2 — Melengkapi Class, Atribut, dan Method yang Belum Ada

**Unsur Prompt:**
- **Role:** Senior Software Architect dan OOP Mentor.
- **Context:** Iterasi ke-2 untuk melengkapi seluruh 6 modul Sevima Mini berdasarkan hasil analisis domain.
- **Components:** Tambah `Payment`, `ProgramStudi`, `Attendance`; lengkapi atribut/method hilang pada `User`, `Enrollment`, `Schedule`, `Dosen`, `CalonMahasiswa`; hapus 3 interface menggantung.
- **Constraints:** Tetap sederhana, relevan 6 modul, hindari class ≥ 20 method, Mermaid valid.
- **Output Format:** Blok kode Mermaid `classDiagram` lengkap saja.

**Teks Prompt Aktual:**
> [Prompt 2 — Melengkapi Class, Atribut, dan Method]
> Role: Anda adalah Senior Software Architect dan OOP Mentor.
> Context: Ini adalah iterasi ke-2 untuk memperbaiki Class Diagram UML sistem akademik Sevima Mini (6 modul: PMB, KRS maks 24 SKS, Jadwal & Ruangan, Nilai & Transkrip, Keuangan SPP, dan Presensi QR Code).
> Components yang perlu dilengkapi dari diagram sebelumnya:
> 1. Tambahkan class inti Payment (atribut: paymentId, semester, tahunAkademik, jumlah, tanggalBayar, status; method: prosesPembayaran, isLunas, getStatus).
> 2. Tambahkan class pendukung ProgramStudi (kodeProdi, namaProdi, jenjang) dan Attendance (attendanceId, tanggal, waktuScan, qrToken, statusKehadiran; method: validasiQR, catatKehadiran).
> 3. Lengkapi atribut dan method yang hilang:
>    - User: tambahkan username dan password, serta method abstrak tampilkanDashboard() untuk polymorphism.
>    - Enrollment: ganti tanggalDaftar dengan semester dan tahunAkademik, tetap pertahankan enrollmentId dan status.
>    - Schedule: pecah jam menjadi jamMulai dan jamSelesai, tambahkan scheduleId, serta method cekBentrok() dan generateQRToken().
>    - Dosen: tambahkan method setujuiEnrollment() dan tolakEnrollment().
>    - CalonMahasiswa: tambahkan atribut daftarBerkas serta method daftarPMB() dan unggahBerkas().
> 4. Hapus 3 interface yang belum memiliki kelas implementasi (IAuthenticatable, IPrerequisiteChecker, IGradeCalculator) agar diagram fokus pada fondasi class Minggu 1.
> Constraints: Jaga desain tetap sederhana, relevan dengan 6 modul Sevima Mini, dan hindari class dengan 20 method atau lebih. Gunakan sintaks Mermaid classDiagram yang valid.
> Output Format: Berikan hanya blok kode Mermaid classDiagram lengkap tanpa penjelasan panjang.

**Ringkasan Output Aktual AI:**
- Berhasil menghasilkan 12 class tanpa interface menggantung; seluruh atribut yang diminta (`Payment`, `ProgramStudi`, `Attendance`, `username`, `password`, `semester`, `tahunAkademik`, `jamMulai`, `jamSelesai`, `tampilkanDashboard()`) berhasil masuk.

**Temuan Kritis dari Output 2:**
1. AI keliru menerapkan *composition* pada `Mahasiswa "1" *-- "0..*" Payment` dan `Schedule "1" *-- "0..*" Attendance`.
2. Kesalahan *aggregation* masih bertahan pada `Enrollment`, `Course o-- Course : prasyarat`, dan `Dosen o-- Course`; sementara relasi `ProgramStudi o-- Dosen` belum dibuat.
3. AI secara spontan menambahkan `Mahasiswa.hitungTotalSKS()` dan `Enrollment.validasiPrasyarat()` yang mulai mengarah ke pelanggaran SRP.

---

### Prompt 3 — Memperbaiki Relasi Inheritance, Association, Aggregation, dan Composition

**Unsur Prompt:**
- **Role:** Senior Software Architect dan UML Designer.
- **Context:** Iterasi ke-3 perbaikan ketepatan semantik relasi UML.
- **Components:** `Inheritance` hanya pada `User`; `Composition` hanya pada `Course *-- Schedule` dan `Enrollment *-- Grade`; `Aggregation` hanya pada `ProgramStudi o-- Dosen` dan `ProgramStudi o-- Mahasiswa`; ubah `Enrollment`, `Payment`, `Attendance`, `prasyarat`, dan `Schedule --> Dosen` menjadi `Association`; tambah dependency PMB `CalonMahasiswa ..> Mahasiswa` dan `Admin ..> CalonMahasiswa`.
- **Constraints:** Bebas *circular dependency*, tidak menyalahgunakan *composition*/*aggregation*, sintaks Mermaid valid.
- **Output Format:** Blok kode Mermaid `classDiagram` lengkap saja.

**Teks Prompt Aktual:**
> [Prompt 3 — Memperbaiki Relasi Inheritance, Association, Aggregation, dan Composition]
> Role: Anda adalah Senior Software Architect dan UML Designer.
> Context: Ini adalah iterasi ke-3 pada Class Diagram sistem akademik Sevima Mini untuk memperbaiki ketepatan semantik relasi UML dari hasil iterasi ke-2.
> Components & Perbaikan Relasi yang diminta:
> 1. Pertahankan Inheritance (<|--) hanya pada hierarki User (User abstrak -> Mahasiswa, Dosen, Admin, CalonMahasiswa).
> 2. Gunakan Composition (*--) HANYA untuk kepemilikan kuat (jika wadah dihapus, bagian kehilangan makna): Course "1" *-- "1..*" Schedule; Enrollment "1" *-- "0..1" Grade.
> 3. Gunakan Aggregation (o--) HANYA untuk kepemilikan lemah (jika wadah dihapus, bagian tetap hidup mandiri): ProgramStudi "0..1" o-- "1..*" Dosen; ProgramStudi "1" o-- "0..*" Mahasiswa.
> 4. Perbaiki relasi yang sebelumnya keliru menggunakan Aggregation/Composition menjadi Association (-- atau -->): Mahasiswa -- Enrollment, Course -- Enrollment, Course --> Course : prasyarat, Schedule --> Dosen : diampu oleh, Mahasiswa -- Payment, Attendance --> Mahasiswa & Schedule.
> 5. Tambahkan relasi Dependency (..>) yang jelas untuk transisi PMB: CalonMahasiswa ..> Mahasiswa dan Admin ..> CalonMahasiswa.
> Constraints: Pastikan tidak ada circular dependency antarclass. Jangan menggunakan composition atau aggregation pada relasi yang bukan whole-part. Output tetap dalam sintaks Mermaid classDiagram yang valid.
> Output Format: Berikan hanya blok kode Mermaid classDiagram lengkap tanpa penjelasan panjang.

**Ringkasan Output Aktual AI:**
- Seluruh kesalahan *aggregation* dan *composition* pada `Enrollment`, `Payment`, `Attendance`, dan `prasyarat` berhasil diluruskan menjadi *association*.
- Relasi `ProgramStudi "0..1" o-- "1..*" Dosen` dan `ProgramStudi "1" o-- "0..*" Mahasiswa` terbentuk dengan tepat.

**Temuan Kritis dari Output 3:**
1. AI tanpa sengaja menghilangkan garis relasi `Dosen ..> Enrollment : menyetujui` padahal `Dosen` memiliki method `setujuiEnrollment()` dan `tolakEnrollment()`.
2. `User.nama` dan `User.email` masih `private (-)` bukan `protected (#)`, tipe desimal tidak seragam (`float` vs `double`), `CalonMahasiswa ..> Mahasiswa` belum bermultiplicity `"0..1"`.
3. Relasi baru `Course "0..*" --> "1" ProgramStudi` berpotensi memicu ketergantungan melingkar apabila digabungkan dengan alur persetujuan KRS.

---

### Prompt 4 — Memperbaiki Visibility Modifier, Encapsulation, dan Multiplicity

**Unsur Prompt:**
- **Role:** Senior Software Architect dan OOP Mentor.
- **Context:** Iterasi ke-4 pengetatan *encapsulation*, keseragaman tipe data, dan kelengkapan *multiplicity*.
- **Components:** `User` (`#nama`, `#email`, `+updatePassword()`), `Mahasiswa` (`-statusAktif`, `+getNim()`, `+getIpk()`, `+updateIpk()`), `Grade` (`-gradeId`, `+isLulus()`, seragamkan `double`), `Admin` (`-divisi`, pisahkan `verifikasiBerkas` & `konversiKeMahasiswa`), kembalikan `Dosen ..> Enrollment` dan tambahkan multiplicity `CalonMahasiswa "1" ..> "0..1" Mahasiswa`.
- **Constraints:** `password` dan atribut sensitif dilarang `public`, pertahankan perbaikan relasi iterasi ke-3, jangan tambah class baru.
- **Output Format:** Blok kode Mermaid `classDiagram` lengkap saja.

**Teks Prompt Aktual:**
> [Prompt 4 — Memperbaiki Visibility Modifier, Encapsulation, dan Multiplicity]
> Role: Anda adalah Senior Software Architect dan OOP Mentor.
> Context: Ini adalah iterasi ke-4 pada Class Diagram sistem akademik Sevima Mini untuk memperketat penerapan encapsulation, konsistensi visibility modifier, tipe data, dan akurasi multiplicity.
> Components yang perlu diperbaiki dari hasil iterasi ke-3:
> 1. Class User: userId, username, password private (-); nama dan email protected (#); tambah +updatePassword(oldPwd String, newPwd String) boolean.
> 2. Class Mahasiswa: nim, semesterAktif, ipk, statusAktif private (-); tambah +getNim(), +getIpk(), +updateIpk(ipkBaru double).
> 3. Class Grade & tipe data: tambah -gradeId dan +isLulus(); samakan seluruh bilangan desimal menjadi double.
> 4. Class Admin & CalonMahasiswa: tambah -divisi dan pisahkan verifikasiBerkas serta konversiKeMahasiswa di Admin; tambah +getStatusSeleksi() di CalonMahasiswa.
> 5. Kembalikan Dosen ..> Enrollment : menyetujui; tambah multiplicity CalonMahasiswa "1" ..> "0..1" Mahasiswa : dikonversi.
> Constraints: Password dan atribut sensitif dilarang bersifat public (+). Pertahankan relasi iterasi ke-3. Jangan tambahkan class baru yang belum diminta.
> Output Format: Berikan hanya blok kode Mermaid classDiagram lengkap tanpa penjelasan panjang.

**Ringkasan Output Aktual AI:**
- Seluruh 12 class kini memiliki *visibility modifier* lengkap, `password` dan `ipk` aman (`private`), `nama` dan `email` `protected`, tipe bilangan desimal seragam `double`, serta seluruh relasi memiliki *multiplicity*.

**Temuan Kritis dari Output 4:**
- Masih terdapat potensi pelanggaran SRP (`Mahasiswa.hitungTotalSKS()`, `Enrollment.validasiPrasyarat()`, `Schedule.generateQRToken()`) dan perlu audit formal *circular dependency*.

---

### Prompt 5 — Audit Desain terhadap Prinsip SOLID, SRP, dan Circular Dependency

**Unsur Prompt:**
- **Role:** Senior Software Architect dan OOP Code Reviewer.
- **Context:** Audit formal iterasi ke-5 sebelum refactoring akhir (memastikan kebutuhan KRS 24 SKS, prasyarat, bentrok jadwal, double enrollment, serta IPS/IPK & transkrip tidak menciptakan God Object).
- **Components:** Seluruh 12 class dan relasinya dari iterasi ke-4.
- **Constraints:** Fokus SRP, anti God Object, cek *circular dependency*, berbasis temuan nyata saja, tanpa pattern rumit di luar Minggu 1.
- **Output Format:** Daftar terstruktur berisi (1) Temuan SRP/God Object, (2) Evaluasi Circular Dependency, (3) Rekomendasi Refactor Konkret.

**Teks Prompt Aktual:**
> [Prompt 5 — Audit Desain terhadap Prinsip SOLID, SRP, dan Circular Dependency]
> Role: Anda adalah Senior Software Architect dan OOP Code Reviewer.
> Context: Ini adalah tahap audit (iterasi ke-5) terhadap Class Diagram UML Sevima Mini hasil iterasi ke-4 sebelum tahap refactoring akhir. Sistem harus memenuhi kebutuhan bisnis KRS (batas maksimal 24 SKS, cek prasyarat, cek jadwal bentrok, cegah double enrollment) dan perhitungan IPS/IPK serta pembuatan transkrip tanpa menciptakan God Object.
> Components yang diaudit: Seluruh 12 class dan relasinya pada Class Diagram iterasi ke-4.
> Constraints: Fokus utama pada Single Responsibility Principle (SRP), pencegahan God Object, serta pemeriksaan circular dependency. Berikan temuan spesifik berdasarkan class dan method yang benar-benar ada pada diagram iterasi ke-4. Jangan tambahkan desain pattern rumit yang tidak relevan untuk Minggu 1.
> Output Format: Daftar terstruktur berisi (1) Temuan Pelanggaran SRP / Risiko God Object, (2) Evaluasi Circular Dependency, dan (3) Rekomendasi Refactor Konkret untuk iterasi ke-6.

**Ringkasan Output Aktual AI:**
- Berhasil mengidentifikasi temuan kritis yang sangat bernilai:
  1. **Siklus nyata:** `Course -> Schedule -> Dosen -> Enrollment <-> Course`.
  2. **Pelanggaran SRP nyata:** `Mahasiswa.ambilKRS()` & `hitungTotalSKS()`, `Enrollment.validasiPrasyarat()`, dan `Schedule.generateQRToken()` (lintas modul).
  3. **Coupling dua arah:** asosiasi `--` pada `Mahasiswa -- Enrollment`, `Course -- Enrollment`, dan `Mahasiswa -- Payment`.
- AI merekomendasikan pemisahan beberapa service (`KRSService`, `TranscriptService`, `PMBService`, `AttendanceService`), namun secara arsitektural kita menyaring rekomendasi tersebut agar tidak *over-engineering* di Minggu 1 (cukup `KRSValidator` dan `TranscriptService`, serta memindahkan `generateQRToken()` ke `Attendance`, sambil mempertahankan `tampilkanDashboard()` untuk *polymorphism*).

---

### Prompt 6 — Refactoring SOLID (SRP) dan Eliminasi Circular Dependency

**Unsur Prompt:**
- **Role:** Senior Software Architect dan UML Designer.
- **Context:** Iterasi ke-6 menerapkan hasil audit SRP dan memutus *circular dependency* secara selektif tanpa *over-engineering*.
- **Components:** Tambah tepat 2 service (`KRSValidator`, `TranscriptService`); bersihkan `Mahasiswa`, `Enrollment`, dan `Schedule`; balik arah `Dosen --> Schedule`; ubah asosiasi transaksi menjadi searah (`Enrollment --> Mahasiswa`, `Enrollment --> Course`, `Payment --> Mahasiswa`); ubah `Course --> ProgramStudi` menjadi `ProgramStudi o-- Course`.
- **Constraints:** Class tetap ramping (< 20 method), seluruh visibility & multiplicity lengkap, sintaks Mermaid 100% valid.
- **Output Format:** Blok kode Mermaid `classDiagram` final hasil refactor tanpa penjelasan panjang.

**Teks Prompt Aktual:**
> [Prompt 6 — Refactoring SOLID (SRP) dan Eliminasi Circular Dependency]
> Role: Anda adalah Senior Software Architect dan UML Designer.
> Context: Ini adalah iterasi ke-6 untuk menerapkan hasil audit SOLID dan eliminasi circular dependency pada Class Diagram sistem akademik Sevima Mini (tetap fokus pada scope Minggu 1 tanpa over-engineering).
> Components & Perubahan Refactoring:
> 1. Tambahkan tepat 2 class service pendukung sesuai fokus SRP materi PBO: KRSValidator dan TranscriptService (jangan tambahkan PMBService, GradeService, atau AttendanceService).
> 2. Terapkan SRP: hapus hitungTotalSKS() & ambilKRS() dari Mahasiswa; hapus validasiPrasyarat() dari Enrollment; pindahkan generateQRToken() dari Schedule ke Attendance; pertahankan tampilkanDashboard() pada User dan turunannya.
> 3. Putus circular dependency: ubah ke Dosen "1" --> "0..*" Schedule; ubah Enrollment & Payment menjadi asosiasi searah; ubah Course --> ProgramStudi menjadi ProgramStudi "1" o-- "0..*" Course; hubungkan KRSValidator dan TranscriptService satu arah.
> Constraints: Total class tetap ramping (< 20 method), visibility modifier lengkap, password private (-), multiplicity lengkap, sintaks Mermaid valid.
> Output Format: Berikan hanya blok kode Mermaid classDiagram final hasil refactor tanpa penjelasan panjang.

**Ringkasan Output Aktual AI:**
- Menghasilkan 14 class lengkap dengan `KRSValidator` dan `TranscriptService`, serta seluruh relasi utama bebas dari siklus ketergantungan.

**Temuan Sisa yang Diperbaiki Secara Manual (Menjadi `class-diagram-final.mmd`):**
1. `Admin.-adminId` masih redundan dengan `User.-userId` → direvisi menjadi `-kodeAdmin`.
2. `Course` dan `Enrollment` belum memiliki getter (`getKodeMK()`, `getSks()`, `getPrasyarat()`, `getCourse()`, `getSemester()`) yang diperlukan `KRSValidator` dan `TranscriptService` agar tidak melanggar enkapsulasi → ditambahkan manual.
3. `Payment.prosesPembayaran()` belum memiliki parameter `nominal double` → diperbaiki manual.
4. `ProgramStudi` belum memiliki method pengelolaan anggota agregasi (`tambahDosen`, `tambahMahasiswa`) → ditambahkan manual.
5. `Admin ..> Mahasiswa : menerbitkan NIM` belum digambarkan padahal `konversiKeMahasiswa()` mengembalikan `Mahasiswa` → ditambahkan manual.
6. Penyeragaman penamaan (`kodeMK`, `namaMK`, `bidangKeahlian`, `nomorPendaftaran`, `inputNilai`, `tolakEnrollment(enrollment, alasan)`) dan penghapusan method ambigu `CalonMahasiswa.daftarUlang()`.

---

## 3. Ringkasan Perbandingan Hasil AI vs Revisi Manual

Detail lengkap perbandingan *before-after* serta dasar prinsip OOP/UML untuk setiap perubahan didokumentasikan pada [`docs/validasi-dan-revisi.md`](../docs/validasi-dan-revisi.md). Secara garis besar:

- **Kontribusi AI:** Mempercepat pembuatan kerangka sintaks Mermaid, memunculkan opsi pemisahan modul, dan membantu mendeteksi siklus ketergantungan tersembunyi (`Course -> Schedule -> Dosen -> Enrollment <-> Course`) pada Prompt 5.
- **Kontribusi Revisi Manusia (Arsitek):** Menolak *over-engineering* (menghapus 3 interface kosong di Prompt 1 dan menahan pembuatan service berlebihan di Prompt 5), meluruskan kesalahan semantik *aggregation* vs *composition* vs *association*, menjaga kontrak enkapsulasi melalui getter yang tepat, serta memverifikasi topologi graf bebas siklus.

---

## 4. Catatan Transparansi Penggunaan AI

1. Seluruh 6 prompt di atas benar-benar dieksekusi secara berurutan pada sesi AI LLM terpisah, bukan sekadar contoh fiktif.
2. Output asli Prompt 1 disimpan tanpa modifikasi pada [`diagrams/class-diagram.mmd`](../diagrams/class-diagram.mmd), sedangkan hasil akhir setelah iterasi dan revisi manual disimpan pada [`diagrams/class-diagram-final.mmd`](../diagrams/class-diagram-final.mmd).
3. Tidak ada klaim kesalahan AI yang dikarang; setiap revisi yang tercatat di [`docs/validasi-dan-revisi.md`](../docs/validasi-dan-revisi.md) merujuk langsung pada output aktual dari iterasi terkait.
4. Catatan siklus refleksi **OPAR** (*Observe, Plan, Act, Reflect*) didokumentasikan terpisah pada [`docs/OPAR.md`](../docs/OPAR.md).
