# Modul Nilai & Transkrip Akademik (Tugas Minggu 9 & 10)

Aplikasi web full-stack **Sistem Informasi Akademik — Modul Nilai & Transkrip** menggunakan **FastAPI**, **SQLAlchemy 2.0**, **Alembic**, **SQLite (Trigger & View)**, **Jinja2**, dan **ReportLab PDF Generator**.

## Fitur Utama

1. **Grade Management**: Input nilai berdasarkan NIM, pemilihan mata kuliah & semester, konversi otomatis nilai huruf (`A–E`) ke nilai angka, edit nilai dengan alasan wajib, pencarian & filter multi-kriteria.
2. **GPA Calculator (`app/services/gpa_calculator.py`)**: Business logic terpisah untuk `calculate_ips(nim, semester)`, `calculate_ipk(nim)`, dan `get_transcript(nim)` dengan perhitungan berbobot SKS, kelulusan minimal `D (2.00)`, nilai tertinggi untuk mata kuliah yang diulang, dan sinkronisasi IPK otomatis di seluruh modul (termasuk saat bobot SKS mata kuliah diperbarui).
3. **PDF Generator (`app/services/pdf_generator.py` & `app/templates/transcript_pdf.html`)**: Transkrip Akademik formal A4 lengkap dengan logo universitas placeholder (`app/static/img/logo_universitas.png` & `.svg`), biodata mahasiswa, tabel per semester, ringkasan Total SKS/IPK/Predikat, tanggal penerbitan, tanda tangan Dekan placeholder (`app/static/img/ttd_dekan.png` & `.svg`), dan area stempel universitas.
4. **Business Rules (Backend & DB)**: Validasi presensi minimal 75%, kelulusan minimal D (2.00), predikat kelulusan yang mudah dikonfigurasi di `app/core/academic_rules.py`, dan sinkronisasi IPK otomatis.
5. **Audit Trail Permanen (`grade_history`)**: Direkam otomatis oleh SQLite database trigger `trg_grades_after_update` pada setiap `UPDATE` nilai maupun presensi, dilindungi trigger immutability `trg_grade_history_prevent_update` agar tidak dapat diubah, dan ditampilkan dari database view `v_student_grade_history` dengan filter mahasiswa, mata kuliah, semester, serta rentang tanggal perubahan.
6. **8 Halaman Antarmuka Bahasa Indonesia**: Dashboard, Data Mahasiswa, Data Mata Kuliah & Semester, Input Nilai, Daftar Nilai, Perhitungan IPS/IPK, Transkrip Akademik, dan Riwayat Perubahan Nilai.

## Cara Menjalankan Aplikasi

```powershell
# 1. Masuk ke folder proyek
cd C:\Users\tyopu\Downloads\modul-nilai-transkrip

# 2. Jalankan migrasi Alembic (opsional, otomatis diinisialisasi saat startup)
.\.venv\Scripts\alembic.exe upgrade head

# 3. Isi data awal (opsional, otomatis di-seed jika database kosong)
.\.venv\Scripts\python.exe -m app.db.seed

# 4. Jalankan server aplikasi
.\.venv\Scripts\python.exe run.py
```

Buka browser di: `http://127.0.0.1:8000` (Swagger API: `http://127.0.0.1:8000/docs`).

## Akun Demo

| Role  | Username | Password   | Nama Lengkap                    |
|-------|----------|------------|---------------------------------|
| Dosen | `dosen1` | `dosen123` | Dr. Budi Santoso, M.T.          |
| Dosen | `dosen2` | `dosen123` | Prof. Dr. Siti Rahmawati, M.Sc. |
| Admin | `admin`  | `admin123` | Dr. Hendra Wijaya, M.Kom.       |

## Menjalankan Unit & Integration Test

```powershell
.\.venv\Scripts\pytest.exe -v
```
