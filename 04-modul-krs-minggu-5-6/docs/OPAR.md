# Dokumentasi OPAR – Tugas Minggu 5–6 (Modul KRS)

*(Catatan: Struktur berikut disusun sebagai catatan reflektif pengerjaan tugas secara ringkas dan dapat disesuaikan apabila dosen memberikan template khusus).*

## 1. Objective (Tujuan Pengerjaan)
Membangun modul backend pengisian Kartu Rencana Studi (KRS) yang terintegrasi dengan sistem PMB menggunakan FastAPI dan SQLAlchemy 2.0, lengkap dengan validasi aturan akademik (batas 24 SKS, prasyarat minimal nilai C, deteksi jadwal bentrok, pencegahan duplikasi), manajemen status berbasis *State Machine*, optimasi query SQL, serta pengujian otomatis menggunakan `pytest` dan `hypothesis`.

## 2. Process / Plan (Tahapan Pelaksanaan)
1. **Audit Project**: Memeriksa struktur project PMB Minggu 3–4 (`app/database.py`, `app/models/calon_mahasiswa.py`, `alembic/`).
2. **Perancangan Schema & Migrasi**: Menambahkan tabel `skala_nilai`, `matakuliah`, `prerequisite`, `krs`, dan `krs_detail` beserta index dan constraint integritas.
3. **Implementasi Business Logic**: Membangun *Chain of Responsibility* untuk 4 validator, *State Machine* untuk status KRS (`DRAFT`, `SUBMITTED`, `APPROVED`, `REVISION`), dan `KRSManager` dengan transaksi atomik.
4. **Optimasi Query & API**: Menyusun query pengecekan prasyarat dengan `NOT EXISTS`, memeriksa `EXPLAIN QUERY PLAN`, dan mengekspos 7 endpoint `/api/krs/{nim}...`.
5. **Pengujian**: Menjalankan unit test, integration test, dan property-based test 1.000 contoh dengan Hypothesis.

## 3. Action & Result (Tindakan & Hasil Aktual)
- **Database & Migrasi**: Berhasil membuat 5 tabel baru dan mengisi *seed data* skala nilai A–E, 11 mata kuliah, aturan prasyarat, serta data uji mahasiswa NIM `2025001-0001`.
- **Validasi & State Machine**: Berhasil menolak KRS > 24 SKS, menolak jadwal bentrok, menolak MK tanpa prasyarat minimal C, dan mencegah lompatan status langsung `DRAFT -> APPROVED`.
- **Testing**: Seluruh 10+ skenario `pytest` dan 1.000 kombinasi acak `hypothesis` berhasil dieksekusi.

## 4. Reflection (Refleksi Pembelajaran)
- Memisahkan validasi menggunakan pola *Chain of Responsibility* jauh lebih rapi dibandingkan menumpuk banyak percabangan `if-else` di dalam endpoint API.
- Penggunaan `hypothesis` dengan 1.000 kasus acak memastikan bahwa batas maksimal 24 SKS tetap terjaga pada berbagai kombinasi urutan pengambilan mata kuliah.
