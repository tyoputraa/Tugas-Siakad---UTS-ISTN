# Analisis Domain Sistem Akademis — Sevima Mini

**Mata Kuliah:** Pemrograman Berorientasi Objek (PBO) — Minggu 1 (Eksplorasi & Prompt Engineering)  
**Proyek:** Sevima Mini (Sistem Informasi Akademik Sederhana)  
**Cakupan:** Analisis domain sebagai fondasi perancangan Class Diagram UML (khusus materi Minggu 1)

---

## 1. Gambaran Umum Sistem

**Sevima Mini** adalah sistem informasi akademik sederhana untuk perguruan tinggi skala kecil yang akan dikembangkan secara bertahap dari Minggu 3 hingga Minggu 16. Pada Minggu 1, fokus utama adalah memahami kebutuhan bisnis dari keenam modul utama lalu menerjemahkannya ke dalam struktur class, atribut, method, serta relasi UML yang bersih dan mengikuti prinsip OOP dan SOLID (khususnya *Single Responsibility Principle*).

### Enam Modul Utama Sevima Mini

| No | Modul | Ringkasan Kebutuhan Bisnis |
| :-: | :--- | :--- |
| 1 | **PMB (Penerimaan Mahasiswa Baru)** | Calon mahasiswa mendaftar dengan nomor pendaftaran dan berkas, admin memverifikasi berkas, lalu jika diterima sistem membuat akun `Mahasiswa` baru dan menerbitkan NIM. |
| 2 | **KRS (Kartu Rencana Studi)** | Mahasiswa memilih mata kuliah (`Course`) tiap semester melalui `Enrollment` dengan batas maksimal **24 SKS**, wajib lulus mata kuliah prasyarat, bebas pendaftaran ganda, dan bebas jadwal bentrok, lalu disetujui oleh Dosen PA. |
| 3 | **Jadwal & Ruangan** | Setiap mata kuliah memiliki satu atau lebih jadwal kelas (`Schedule`) yang memuat hari, jam mulai, jam selesai, ruangan, dan dosen pengampu; digunakan untuk deteksi bentrok jadwal dan presensi. |
| 4 | **Nilai & Transkrip** | Dosen menginput nilai angka dan nilai huruf pada setiap `Enrollment` mahasiswa; kumpulan nilai digunakan untuk menghitung IPS/IPK dan menghasilkan transkrip secara terpisah. |
| 5 | **Keuangan / Pembayaran SPP** | Mencatat tagihan dan pembayaran SPP mahasiswa per semester (jumlah, tanggal bayar, status lunas/belum lunas). Detail integrasi bank/payment gateway diabstraksikan untuk tahap implementasi berikutnya. |
| 6 | **Presensi dengan QR Code** | Mahasiswa melakukan scan QR Code berdasarkan jadwal kuliah yang aktif (`Schedule`), lalu sistem memvalidasi jadwal dan mencatat status kehadiran (`Attendance`). |

---

## 2. Analisis Kata Benda dan Kata Kerja (Noun & Verb Analysis)

Analisis dilakukan dengan membedah kalimat kebutuhan bisnis tiap modul untuk memisahkan kata benda (kandidat class atau atribut) dan kata kerja (kandidat method/perilaku).

### 2.1 Ekstraksi dari Pernyataan Kebutuhan

1. **Autentikasi & Peran Pengguna**
   - *Pernyataan:* "**Mahasiswa**, **dosen**, **admin**, dan **calon mahasiswa** adalah **pengguna** sistem yang memiliki **ID**, **username**, **password**, **nama**, dan **email** untuk *login*, *logout*, serta *menampilkan dashboard* sesuai perannya."
   - *Kata Benda:* Pengguna (`User`), Mahasiswa, Dosen, Admin, CalonMahasiswa, ID, username, password, nama, email, dashboard.
   - *Kata Kerja:* login, logout, tampilkanDashboard.

2. **Modul PMB**
   - *Pernyataan:* "**Calon mahasiswa** *mendaftar* melalui PMB menggunakan **nomor pendaftaran** dan **berkas**, kemudian **admin** *memverifikasi berkas* dan *memperbarui status seleksi*, lalu sistem *menerbitkan NIM* serta *membuat akun mahasiswa* baru."
   - *Kata Benda:* CalonMahasiswa, nomor pendaftaran, berkas, status seleksi, Admin, NIM, Mahasiswa.
   - *Kata Kerja:* mendaftarPMB, unggahBerkas, cekStatusSeleksi, verifikasiBerkas, terbitkanNIM.

3. **Modul KRS**
   - *Pernyataan:* "**Mahasiswa** pada suatu **program studi** *mengajukan KRS* dengan memilih **mata kuliah** (**kode**, **nama**, **SKS**, **prasyarat**) pada **semester** dan **tahun akademik** tertentu melalui **pendaftaran mata kuliah** (`Enrollment`). Sistem *memvalidasi* **batas maksimal 24 SKS**, **kelulusan prasyarat**, **jadwal bentrok**, dan **pendaftaran ganda**, lalu **dosen** *menyetujui* atau *menolak* pendaftaran tersebut."
   - *Kata Benda:* Mahasiswa, ProgramStudi, KRS/Enrollment, Course, kode, nama, SKS, prasyarat, semester, tahun akademik, status pendaftaran, Dosen.
   - *Kata Kerja:* ajukanKRS, validasiSKS, validasiPrasyarat, validasiBentrok, cegahPendaftaranGanda, setujuiKRS, tolakKRS.

4. **Modul Jadwal & Ruangan**
   - *Pernyataan:* "Setiap **mata kuliah** memiliki **jadwal** yang berisi **hari**, **jam mulai**, **jam selesai**, dan **ruangan**, serta *diampu* oleh seorang **dosen** yang bernaung di sebuah **program studi**."
   - *Kata Benda:* Course, Schedule, hari, jam mulai, jam selesai, ruangan, Dosen, ProgramStudi.
   - *Kata Kerja:* cekBentrokJadwal, aturJadwal, tampilkanJadwal.

5. **Modul Nilai & Transkrip**
   - *Pernyataan:* "**Dosen** *menginput* **nilai** (**nilai angka**, **nilai huruf**) pada setiap **enrollment** mahasiswa. Sistem *mengonversi* nilai angka ke huruf, *menghitung IPS/IPK*, dan *menghasilkan transkrip*."
   - *Kata Benda:* Dosen, Grade, nilai angka, nilai huruf, Enrollment, IPS, IPK, transkrip.
   - *Kata Kerja:* inputNilai, konversiNilaiHuruf, hitungBobot, hitungIPS, hitungIPK, generateTranskrip.

6. **Modul Keuangan / Pembayaran SPP**
   - *Pernyataan:* "**Mahasiswa** memiliki catatan **pembayaran** SPP per semester yang menyimpan **jumlah pembayaran**, **tanggal pembayaran**, dan **status pembayaran** untuk *memproses pembayaran* dan *memverifikasi pelunasan*."
   - *Kata Benda:* Mahasiswa, Payment, semester, jumlah pembayaran, tanggal pembayaran, status pembayaran.
   - *Kata Kerja:* buatTagihan, prosesPembayaran, cekStatusLunas.

7. **Modul Presensi QR Code**
   - *Pernyataan:* "**Mahasiswa** *memindai QR Code* saat perkuliahan berlangsung sesuai **jadwal**, lalu sistem *mencatat kehadiran* dengan **tanggal**, **waktu scan**, dan **status kehadiran**."
   - *Kata Benda:* Mahasiswa, QR Code, Schedule, Attendance, tanggal, waktu scan, status kehadiran.
   - *Kata Kerja:* generateQRToken, scanQRPresensi, catatKehadiran.

---

## 3. Penyaringan Kandidat Class (Class vs Atribut vs Diabaikan)

Tidak semua kata benda layak dijadikan class. Suatu kata benda hanya dijadikan class jika memiliki **identitas, data, dan perilaku sendiri** serta dibutuhkan sebagai fondasi sistem Minggu 1.

### 3.1 Kata Benda yang Ditetapkan Menjadi Class

| Kategori | Nama Class | Alasan Menjadi Class |
| :--- | :--- | :--- |
| **Hierarki User** | `User` *(abstract)* | Base class abstrak untuk data dan perilaku umum semua pengguna sistem (`login`, `logout`, `tampilkanDashboard`). Tidak pernah diinstansiasi langsung. |
| **Hierarki User** | `Mahasiswa` | Pengguna dengan atribut spesifik (`nim`, `semester`, `ipk`) dan peran akademik khusus. |
| **Hierarki User** | `Dosen` | Pengguna dengan atribut spesifik (`nidn`, `bidangKeahlian`) yang mengampu jadwal, menyetujui KRS, dan menginput nilai. |
| **Hierarki User** | `Admin` | Pengguna pengelola sistem dengan atribut (`kodeAdmin`, `divisi`) yang memverifikasi PMB dan mengelola data akademik. |
| **Hierarki User** | `CalonMahasiswa` | Pendaftar PMB dengan `nomorPendaftaran`, `statusSeleksi`, dan data berkas sebelum resmi menjadi `Mahasiswa`. |
| **Class Inti** | `Course` | Entitas mata kuliah dengan kode, nama, SKS, serta relasi prasyarat terhadap mata kuliah lain. |
| **Class Inti** | `Enrollment` | Class penghubung (*association class*) yang memecah relasi *many-to-many* antara `Mahasiswa` dan `Course`, sekaligus menyimpan `semester`, `tahunAkademik`, dan `status`. |
| **Class Inti** | `Schedule` | Entitas jadwal perkuliahan (`hari`, `jamMulai`, `jamSelesai`, `ruangan`) yang memiliki perilaku pengecekan bentrok waktu. |
| **Class Inti** | `Grade` | Entitas nilai (`nilaiAngka`, `nilaiHuruf`) yang melekat secara eksklusif pada satu `Enrollment` dan bertanggung jawab atas konversi nilai/kelulusan. |
| **Class Inti** | `Payment` | Entitas keuangan SPP (`jumlah`, `tanggalBayar`, `semester`, `status`) yang mengelola transaksi dan status pelunasan. |
| **Class Pendukung (SRP & Domain)** | `ProgramStudi` | Entitas unit akademik (`kodeProdi`, `namaProdi`, `jenjang`) yang menaungi `Dosen` dan `Mahasiswa` melalui relasi *aggregation* yang sahih. |
| **Class Pendukung (SRP & Domain)** | `Attendance` | Entitas pencatatan presensi berbasis QR Code untuk fondasi modul ke-6 yang terhubung ke `Mahasiswa` dan `Schedule`. |
| **Service Pendukung (SRP)** | `KRSValidator` | Memisahkan aturan validasi KRS (batas 24 SKS, prasyarat, bentrok jadwal, pendaftaran ganda) agar `Mahasiswa` tidak berubah menjadi *God Object*. |
| **Service Pendukung (SRP)** | `TranscriptService` | Memisahkan perhitungan IPS/IPK dan penyusunan transkrip dari class `Mahasiswa` demi kepatuhan pada *Single Responsibility Principle* (SRP). |

### 3.2 Kata Benda yang Cukup Menjadi Atribut

| Kata Benda | Menjadi Atribut pada Class | Alasan |
| :--- | :--- | :--- |
| `NIM` | `Mahasiswa.nim` | Nilai identifikasi tunggal, tidak memiliki perilaku mandiri. |
| `NIDN` | `Dosen.nidn` | Nomor identitas dosen, cukup berupa atribut `String`. |
| `Nomor Pendaftaran`, `Status Seleksi`, `Berkas` | `CalonMahasiswa` | Pada tahap fondasi Minggu 1, berkas pendaftaran cukup direpresentasikan secara ringkas (daftar URL/nama dokumen) agar desain tidak terlalu kompleks. |
| `Kode MK`, `Nama MK`, `SKS` | `Course` | Properti inheren dari mata kuliah. |
| `Ruangan` | `Schedule.ruangan` | Sesuai spesifikasi Minggu 1, ruangan berupa atribut `String` pada `Schedule`. *(Asumsi: dapat diekstrak menjadi class `Room` pada iterasi lanjutan bila dibutuhkan manajemen kapasitas/fasilitas ruangan).* |
| `Nilai Angka`, `Nilai Huruf` | `Grade` | Properti inti dari nilai ujian/akhir. |
| `IPK` | `Mahasiswa.ipk` *(private)* | Data ringkasan yang dihitung oleh `TranscriptService` dan diperbarui secara terkendali demi *encapsulation*. |
| `QR Code / Token` | `Attendance.qrToken` | Representasi token presensi yang cukup berupa atribut `String` pada tahap desain awal. |

### 3.3 Kata Benda yang Tidak Dijadikan Class (Di Luar Scope Minggu 1)

- **Kampus, Gedung, Kantin, Perpustakaan:** Tidak disebut dalam kebutuhan 6 modul inti Sevima Mini.
- **Bank / PaymentGateway:** Diabstraksikan sesuai prinsip *Abstraction* (detail bank/integrasi pembayaran baru ditentukan pada tahap implementasi modul keuangan).
- **NotificationService:** Dicatat sebagai kandidat layanan di Minggu 2 saat merancang *Sequence Diagram* (notifikasi persetujuan KRS ke Dosen PA dan notifikasi presensi), namun tidak dipaksakan pada Class Diagram Minggu 1 agar struktur tetap ramping.

---

## 4. Rancangan Atribut, Method, dan Encapsulation per Class

Aturan *encapsulation*: seluruh atribut sensitif (terutama `password`, `ipk`, `status`, `nilaiAngka`, `jumlah`) bersifat `private (-)` atau `protected (#)` bila diperlukan oleh subclass; akses dari luar melalui method `public (+)`.

| Class | Atribut Utama (dengan Visibility) | Method Utama (dengan Visibility) | Tanggung Jawab Tunggal (SRP) |
| :--- | :--- | :--- | :--- |
| `User` *(abstract)* | `- userId: String`<br>`- username: String`<br>`- password: String`<br>`# nama: String`<br>`# email: String` | `+ login(username, password): boolean`<br>`+ logout(): void`<br>`+ updatePassword(oldPwd, newPwd): boolean`<br>`+ tampilkanDashboard(): void`* (abstract) | Identitas & autentikasi dasar seluruh pengguna. |
| `Mahasiswa` | `- nim: String`<br>`- semesterAktif: int`<br>`- ipk: double`<br>`- statusAktif: String` | `+ getNim(): String`<br>`+ getIpk(): double`<br>`+ updateIpk(ipkBaru): void`<br>`+ ajukanKRS(course, semester, tahunAkademik): Enrollment`<br>`+ tampilkanDashboard(): void` | Menyimpan data akademik dasar & inisiasi aksi mahasiswa. |
| `Dosen` | `- nidn: String`<br>`- bidangKeahlian: String` | `+ getNidn(): String`<br>`+ setujuiEnrollment(enrollment): void`<br>`+ tolakEnrollment(enrollment, alasan): void`<br>`+ inputNilai(enrollment, nilaiAngka): Grade`<br>`+ tampilkanDashboard(): void` | Pengampuan kelas, persetujuan KRS, dan penilaian. |
| `Admin` | `- kodeAdmin: String`<br>`- divisi: String` | `+ verifikasiBerkas(calon): boolean`<br>`+ konversiKeMahasiswa(calon, prodi): Mahasiswa`<br>`+ kelolaCourse(course): void`<br>`+ tampilkanDashboard(): void` | Administrasi PMB dan pengelolaan data master akademik. |
| `CalonMahasiswa` | `- nomorPendaftaran: String`<br>`- statusSeleksi: String`<br>`- daftarBerkas: List<String>` | `+ daftarPMB(): void`<br>`+ unggahBerkas(namaFile): void`<br>`+ getStatusSeleksi(): String`<br>`+ tampilkanDashboard(): void` | Pengelolaan proses pendaftaran sebelum menjadi mahasiswa resmi. |
| `ProgramStudi` | `- kodeProdi: String`<br>`- namaProdi: String`<br>`- jenjang: String` | `+ getKodeProdi(): String`<br>`+ getNamaProdi(): String`<br>`+ tambahDosen(dosen): void`<br>`+ tambahMahasiswa(mahasiswa): void` | Pengelompokan administratif dosen dan mahasiswa per prodi. |
| `Course` | `- kodeMK: String`<br>`- namaMK: String`<br>`- sks: int`<br>`- prasyarat: List<Course>` | `+ getKodeMK(): String`<br>`+ getSks(): int`<br>`+ getPrasyarat(): List<Course>`<br>`+ tambahPrasyarat(course): void`<br>`+ tambahSchedule(schedule): void` | Informasi mata kuliah, prasyarat, dan kepemilikan jadwal. |
| `Enrollment` | `- enrollmentId: String`<br>`- semester: int`<br>`- tahunAkademik: String`<br>`- status: String` | `+ getStatus(): String`<br>`+ ubahStatus(statusBaru): void`<br>`+ setGrade(grade): void`<br>`+ getGrade(): Grade` | Jembatan *many-to-many* `Mahasiswa`–`Course` per semester & status KRS. |
| `Schedule` | `- scheduleId: String`<br>`- hari: String`<br>`- jamMulai: Time`<br>`- jamSelesai: Time`<br>`- ruangan: String` | `+ cekBentrok(scheduleLain): boolean`<br>`+ getInfoJadwal(): String`<br>`+ generateQRToken(): String` | Waktu, ruang kuliah, deteksi bentrok, dan token presensi. |
| `Grade` | `- gradeId: String`<br>`- nilaiAngka: double`<br>`- nilaiHuruf: String`<br>`- bobot: double` | `+ hitungNilaiHuruf(): String`<br>`+ getBobot(): double`<br>`+ isLulus(): boolean` | Representasi nilai akhir & konversi mutu pada satu `Enrollment`. |
| `Payment` | `- paymentId: String`<br>`- semester: int`<br>`- tahunAkademik: String`<br>`- jumlah: double`<br>`- tanggalBayar: Date`<br>`- status: String` | `+ prosesPembayaran(nominal): boolean`<br>`+ isLunas(): boolean`<br>`+ getStatus(): String` | Pencatatan tagihan dan status pelunasan SPP mahasiswa. |
| `Attendance` | `- attendanceId: String`<br>`- tanggal: Date`<br>`- waktuScan: Time`<br>`- qrToken: String`<br>`- statusKehadiran: String` | `+ validasiQR(token): boolean`<br>`+ catatKehadiran(): void`<br>`+ getStatusKehadiran(): String` | Pencatatan kehadiran mahasiswa per sesi jadwal kuliah. |
| `KRSValidator` | `- maksSks: int` | `+ validasiBatasSKS(enrollments, courseBaru): boolean`<br>`+ validasiPrasyarat(enrollmentsLulus, courseBaru): boolean`<br>`+ validasiJadwalBentrok(enrollmentsAktif, scheduleBaru): boolean`<br>`+ validasiDoubleEnrollment(enrollmentsAktif, courseBaru): boolean` | Validasi aturan bisnis KRS (terpisah dari `Mahasiswa`). |
| `TranscriptService` | *(stateless service)* | `+ hitungIPS(enrollmentsSemester): double`<br>`+ hitungIPK(semuaEnrollments): double`<br>`+ generateTranskrip(mahasiswa, semuaEnrollments): String` | Perhitungan indeks prestasi dan pembuatan ringkasan transkrip. |

---

## 5. Rancangan Relasi Antarclass dan Multiplicity

| Relasi | Jenis UML | Multiplicity | Justifikasi Desain |
| :--- | :--- | :---: | :--- |
| `User` ← `Mahasiswa`, `Dosen`, `Admin`, `CalonMahasiswa` | **Inheritance** (`<\|--`) | — | Hubungan *is-a* murni: keempat peran adalah pengguna sistem yang mewarisi autentikasi dan meng-override `tampilkanDashboard()` (*polymorphism*). |
| `Enrollment` → `Grade` | **Composition** (`*--`) | `1` ke `0..1` | **Kepemilikan kuat:** `Grade` tidak memiliki makna tanpa `Enrollment`. Jika `Enrollment` dibatalkan/dihapus, nilainya ikut terhapus. Bernilai `0..1` karena nilai belum ada saat KRS baru diajukan. |
| `Course` → `Schedule` | **Composition** (`*--`) | `1` ke `1..*` | **Kepemilikan kuat:** Setiap jadwal kelas selalu melekat pada satu mata kuliah tertentu; jika mata kuliah dihapus dari penawaran, jadwal kelasnya kehilangan konteks. |
| `ProgramStudi` → `Dosen` | **Aggregation** (`o--`) | `0..1` ke `1..*` | **Kepemilikan lemah:** Jika program studi ditutup atau dilebur, objek `Dosen` tetap eksis dan dapat dipindahkan ke program studi lain. |
| `ProgramStudi` → `Mahasiswa` | **Aggregation** (`o--`) | `1` ke `0..*` | **Kepemilikan lemah:** Mahasiswa bernaung di suatu prodi, namun identitas `Mahasiswa` tetap hidup secara mandiri apabila prodi mengalami restrukturisasi. |
| `Mahasiswa` — `Enrollment` | **Association** (`--`) | `1` ke `0..*` | Memecah relasi *many-to-many* antara `Mahasiswa` dan `Course`. Satu mahasiswa dapat memiliki nol (baru masuk) hingga banyak `Enrollment`. |
| `Course` — `Enrollment` | **Association** (`--`) | `1` ke `0..*` | Satu mata kuliah dapat diambil pada nol hingga banyak `Enrollment`. |
| `Course` → `Course` | **Self-Association** (`-->`) | `0..*` ke `0..*` | Satu mata kuliah dapat mensyaratkan nol atau lebih mata kuliah prasyarat, dan satu mata kuliah dapat menjadi prasyarat bagi banyak mata kuliah lain. |
| `Schedule` → `Dosen` | **Association** (`-->`) | `0..*` ke `1` | Setiap jadwal kelas diampu oleh tepat satu `Dosen`; seorang `Dosen` dapat mengampu nol hingga banyak jadwal. Arah relasi dibuat terarah (`Schedule --> Dosen`) dan tidak ada relasi balik `Dosen --> Course` agar bebas *circular dependency*. |
| `Mahasiswa` — `Payment` | **Association** (`--`) | `1` ke `0..*` | Satu mahasiswa memiliki riwayat banyak pembayaran SPP (per semester), sementara setiap transaksi `Payment` milik tepat satu `Mahasiswa`. |
| `Attendance` → `Mahasiswa` & `Schedule` | **Association** (`-->`) | `0..*` ke `1` | Setiap catatan kehadiran merujuk pada satu `Mahasiswa` dan satu `Schedule` pada tanggal tertentu. |
| `Admin` ..> `CalonMahasiswa` | **Dependency** (`..>`) | — | `Admin` memverifikasi berkas `CalonMahasiswa` tanpa menyimpan kepemilikan permanen. |
| `CalonMahasiswa` ..> `Mahasiswa` | **Dependency** (`..>`) | `0..1` | Saat diterima PMB, sistem membuat objek `Mahasiswa` baru dari data `CalonMahasiswa` (objek tidak berubah kelas secara langsung di runtime OOP). |
| `KRSValidator` ..> `Enrollment`, `Course`, `Schedule` | **Dependency** (`..>`) | — | Service validasi hanya bergantung satu arah ke entitas domain; entitas domain tidak bergantung balik sehingga tidak menimbulkan *circular dependency*. |
| `TranscriptService` ..> `Mahasiswa`, `Enrollment`, `Grade` | **Dependency** (`..>`) | — | Service transkrip membaca data `Enrollment` & `Grade` untuk menghitung IPS/IPK secara satu arah. |

---

## 6. Asumsi Desain yang Digunakan (Transparan)

1. **Skala Ruang Kuliah:** Atribut `ruangan` disimpan sebagai `String` pada `Schedule` sesuai spesifikasi minimal Minggu 1. Pemisahan menjadi class `Room` dapat dilakukan pada iterasi lanjutan jika dibutuhkan manajemen kapasitas kursi dan fasilitas.
2. **Transisi PMB (`CalonMahasiswa` → `Mahasiswa`):** Karena dalam OOP sebuah objek tidak dapat mengubah tipe kelasnya pada saat runtime, penerimaan PMB dimodelkan dengan pembuatan objek `Mahasiswa` baru oleh `Admin` menggunakan data dari `CalonMahasiswa` yang berstatus lulus seleksi.
3. **Abstraksi Pembayaran:** Detail metode pembayaran dan integrasi bank tidak dimodelkan di Minggu 1 (mengikuti prinsip *Abstraction* dalam materi perkuliahan; akan didetailkan saat implementasi modul keuangan).
4. **KRS dan Enrollment:** Pada sistem sederhana Sevima Mini Minggu 1, `Enrollment` memodelkan pendaftaran per mata kuliah pada semester dan tahun akademik tertentu beserta status persetujuan Dosen PA, sesuai spesifikasi 5 class inti pada lembar tugas.
5. **Ruang Lingkup Minggu 1:** Use Case Diagram, Sequence Diagram PMB/KRS, dan skenario detail error handling sengaja **tidak** dibuat pada tahap ini karena merupakan deliverable Minggu 2.
